"""Isolated Python code runner.

Runs only inside the dedicated Docker sandbox service. The service has no
network, no secrets, a read-only root filesystem and strict container limits.
Each submitted program runs as a unique unprivileged UID in a private tempdir.
"""
import json
import logging
import os
import secrets
import signal
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

SOCKET_PATH = os.environ.get("HUN_SANDBOX_SOCKET", "/run/hun-sandbox/runner.sock")
MAX_REQUEST_BYTES = 220_000
MAX_CODE_CHARS = 50_000
MAX_OUTPUT_CHARS = 8_000
RUN_TIMEOUT_SECONDS = 5
RUN_SLOTS = threading.BoundedSemaphore(4)
LOG = logging.getLogger("hun.sandbox")
ACTIVE_UIDS: set[int] = set()
UID_LOCK = threading.Lock()


def validate_job(payload: dict) -> tuple[str, str]:
    if not isinstance(payload, dict):
        raise ValueError("Job must be a JSON object")
    request_id = payload.get("request_id")
    code = payload.get("code")
    language = payload.get("language")
    if not isinstance(request_id, str) or not 1 <= len(request_id) <= 80:
        raise ValueError("Invalid request_id")
    if language != "python":
        raise ValueError("Only Python execution is supported")
    if not isinstance(code, str) or not code.strip() or len(code) > MAX_CODE_CHARS:
        raise ValueError("Code must contain 1 to 50000 characters")
    return request_id, code


def _limits():
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    resource.setrlimit(resource.RLIMIT_NPROC, (16, 16))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def _truncate(value: str) -> str:
    if len(value) <= MAX_OUTPUT_CHARS:
        return value
    return value[:MAX_OUTPUT_CHARS] + "\n[output truncated]"


def _kill_uid_processes(uid: int):
    proc_root = Path("/proc")
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            status = (entry / "status").read_text(encoding="utf-8")
            uid_line = next(line for line in status.splitlines() if line.startswith("Uid:"))
            process_uid = int(uid_line.split()[1])
            if process_uid == uid:
                os.kill(int(entry.name), signal.SIGKILL)
        except (FileNotFoundError, ProcessLookupError, PermissionError, StopIteration, ValueError):
            continue


def _allocate_uid() -> int:
    with UID_LOCK:
        for _ in range(30_000):
            candidate = secrets.randbelow(30_000) + 20_000
            if candidate not in ACTIVE_UIDS:
                ACTIVE_UIDS.add(candidate)
                return candidate
    raise RuntimeError("No sandbox execution identity is available")


def run_python(code: str) -> dict:
    started = time.monotonic()
    uid = _allocate_uid()
    gid = uid
    try:
        with tempfile.TemporaryDirectory(prefix="hun-job-") as workdir:
            try:
                script = Path(workdir) / "main.py"
                script.write_text(code, encoding="utf-8")
                os.chmod(script, 0o400)
                os.chown(script, uid, gid)
                os.chmod(workdir, 0o700)
                os.chown(workdir, uid, gid)
                with tempfile.TemporaryFile() as stdout_file, tempfile.TemporaryFile() as stderr_file:
                    process = subprocess.Popen(
                        [
                            sys.executable, "-I", "-S", "-c",
                            "import os,runpy,sys; os.chdir(sys.argv[1]); p=sys.argv[2]; sys.argv=[p]; runpy.run_path(p,run_name='__main__')",
                            workdir, str(script),
                        ],
                        env={"PATH": "/usr/bin:/bin", "PYTHONIOENCODING": "utf-8"},
                        stdin=subprocess.DEVNULL,
                        stdout=stdout_file,
                        stderr=stderr_file,
                        close_fds=True,
                        user=uid,
                        group=gid,
                        extra_groups=(),
                        start_new_session=True,
                        preexec_fn=_limits,
                    )
                    timed_out = False
                    try:
                        process.wait(timeout=RUN_TIMEOUT_SECONDS)
                    except subprocess.TimeoutExpired:
                        timed_out = True
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        process.wait(timeout=2)
                    # Kill detached descendants as well; each job has a unique UID.
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    for _ in range(3):
                        _kill_uid_processes(uid)
                        time.sleep(0.02)
                    stdout_file.seek(0)
                    stderr_file.seek(0)
                    stdout = stdout_file.read(MAX_OUTPUT_CHARS + 1).decode("utf-8", errors="replace")
                    stderr = stderr_file.read(MAX_OUTPUT_CHARS + 1).decode("utf-8", errors="replace")
                    exit_code = process.returncode
            finally:
                # Return ownership so TemporaryDirectory can safely remove the private job tree.
                os.chown(workdir, 0, 0)
                os.chmod(workdir, 0o700)
            return {
                "exit_code": exit_code,
                "stdout": _truncate(stdout),
                "stderr": _truncate(stderr),
                "timed_out": timed_out,
                "duration_ms": int((time.monotonic() - started) * 1000),
            }
    finally:
        with UID_LOCK:
            ACTIVE_UIDS.discard(uid)


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        raw = self.rfile.readline(MAX_REQUEST_BYTES + 1)
        if not raw:
            return
        if len(raw) > MAX_REQUEST_BYTES:
            self._respond({"error": "Request too large"})
            return
        try:
            payload = json.loads(raw)
            request_id, code = validate_job(payload)
            if not RUN_SLOTS.acquire(timeout=1):
                self._respond({"request_id": request_id, "error": "Sandbox is at capacity"})
                return
            try:
                result = run_python(code)
            finally:
                RUN_SLOTS.release()
            self._respond({"request_id": request_id, **result})
        except (ValueError, json.JSONDecodeError) as exc:
            self._respond({"error": str(exc)})
        except Exception:
            LOG.exception("Sandbox execution failed")
            self._respond({"error": "Sandbox execution failed"})

    def _respond(self, value):
        self.wfile.write(json.dumps(value, ensure_ascii=False).encode("utf-8") + b"\n")
        self.wfile.flush()


class Server(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    socket_path = Path(SOCKET_PATH)
    socket_path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(socket_path.parent, 0o710)
    try:
        socket_path.unlink()
    except FileNotFoundError:
        pass
    with Server(str(socket_path), Handler) as server:
        os.chown(socket_path, 0, 20_000)
        os.chmod(socket_path, 0o660)
        server.serve_forever(poll_interval=0.5)


if __name__ == "__main__":
    main()
