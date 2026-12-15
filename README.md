# HUN — Hypothetical Universe Network

HUN is an AI-first creation and operations platform with two deliberately separated spaces:

- **HUN Open** — customer-facing products and services.
- **HUN Closed** — private Founder control plane and internal AI workspace.

The initial foundation is a secure, modular monorepo. It is intentionally a starter platform, not yet an autonomous production system.

## Technology

| Layer | Choice |
|---|---|
| Web | Next.js App Router + TypeScript |
| API | Python + FastAPI |
| Data | PostgreSQL |
| Cache / queue foundation | Redis |
| Packaging | Docker Compose / Docker |
| Source control | GitHub |
| Initial hosting target | Railway |

## Repository layout

```text
apps/
  web/                 Next.js customer and Founder interface
services/
  api/                 FastAPI backend and identity service
    app/
      migrations/      SQL schema migrations
      auth.py          Founder login, session, and logout endpoints
      create_founder.py
      migrate.py
infra/docker/
docker-compose.yml
.env.example
```

## Local development

1. Copy `.env.example` to `.env`.
2. Run `docker compose up --build -d`.
3. Apply the identity schema: `docker compose exec api python -m app.migrate`.
4. Create the Founder identity interactively:
   `docker compose exec api python -m app.create_founder --email founder@example.com`.
   The password is entered through a hidden prompt and is never stored in the repository.
5. API health: http://localhost:8000/health
6. API docs: http://localhost:8000/docs\n7. Identity tests: `cd services/api && pip install -r requirements-dev.txt && pytest`

For local HTTP development, `HUN_COOKIE_SECURE=false` is set in the example configuration. HTTPS deployments must set it to `true` and configure the exact production web origin in `HUN_ALLOWED_ORIGINS`.

## Identity API

- `POST /v1/auth/login` — verifies the Founder password and issues an opaque, 12-hour session cookie.
- `GET /v1/auth/me` — validates the session against PostgreSQL.
- `POST /v1/auth/logout` — revokes the server-side session and clears the cookie.

Security properties in this milestone:

- Argon2id password hashing through Argon2's password hasher.
- Cryptographically random session tokens; only SHA-256 token digests are stored.
- HttpOnly, SameSite=Strict cookies; Secure is mandatory in HTTPS deployments.
- Exact Origin allowlist for login/logout and credentialed CORS.
- Redis-backed login throttling; authentication fails closed if the limiter is unavailable.
- Founder-only identity role in the initial schema.
- No default Founder password, bootstrap token, or committed credential.

## Important security boundary

The initial `/closed` route now verifies the Founder session server-side. The rest of the control plane and all future private API operations still require their own authorization checks. Do not expose private Founder data or operational controls in new routes until those checks are implemented.

The local database password in Docker Compose is for disposable development only. Replace it with a strong secret before any shared or hosted environment. Never commit real secrets or expose them through `NEXT_PUBLIC_*` variables.

## Status

Current repository status: Founder identity, role-scoped AI service identities, Core task APIs, Redis queue transport, AI workspaces, and an isolated Python sandbox are implemented and covered by CI. HUN is not yet an autonomous production platform. LLM provider integration, an autonomous task loop, persistent approval tokens, stronger production sandboxing, binary artifact storage, backups, monitoring, and deployment hardening remain future milestones.


## HUN Core Engine v1

The first Core milestone adds deterministic goal routing and a Founder-protected task lifecycle API.

- `POST /v1/core/tasks` — create a task from a goal; Core assigns a suggested specialist and capability.
- `GET /v1/core/tasks` — list tasks by priority and creation time.
- `POST /v1/core/tasks/{id}/transition` — advance a task through the validated lifecycle.
- Every Core API route verifies the Founder session against PostgreSQL.
- SQL migration `003_core_engine.sql` creates task and task-event tables.
- Task planning is currently keyword-based and deterministic; it is not an LLM agent or autonomous worker.
- The Core API creates plans, records lifecycle state, and durably dispatches task-created events to the Redis worker transport; it does not execute code, deploy infrastructure, or call external AI providers.
- AI service credentials, agent execution, approval enforcement, and persistent policy audit integration remain future milestones.

Run all database migrations with:

`docker compose exec api python -m app.migrate`

Run API tests with:

`cd services/api && pip install -r requirements-dev.txt && pytest`


## HUN AI Workspace v1

Founder-managed workspace registry and text artifact storage are available through the API:

- `POST /v1/workspaces` — create a workspace for one of the nine defined AI roles; an optional Core task can be linked.
- `GET /v1/workspaces` — list workspaces with artifact counts.
- `GET /v1/workspaces/{id}` — read workspace metadata and its artifacts.
- `POST /v1/workspaces/{id}/artifacts` — store a bounded text note, plan, code excerpt, result, or reference.
- All endpoints verify the Founder session server-side.
- Migration `004_ai_workspace.sql` adds workspace and artifact tables; the migration runner applies it after earlier migrations.

This milestone established Founder-managed, database-backed text workspaces. Later milestones add scoped AI service identities, bounded agent artifact writes, and an isolated code sandbox. Binary file/blob storage and AI provider connections remain future work. Do not store credentials or secrets as workspace artifacts.


## HUN Infrastructure v1 — Queue and Worker

New Core tasks are now written as `queued` and inserted into a PostgreSQL transactional outbox in the same database transaction. This prevents a task from being committed without a durable dispatch record.

- Migration `005_worker_queue.sql` adds the outbox and idempotent worker receipts.
- The `worker` Docker Compose service dispatches outbox records to Redis Streams (`hun:tasks:v1`) and consumes them through a consumer group.
- The worker recovers idle pending messages and uses a unique outbox event key to prevent duplicate receipts.
- `GET /v1/core/tasks/{id}/queue` reports dispatch and worker-receipt state; it remains Founder-session protected.
- Worker receipts explicitly state that an AI runtime is still required. The worker does not interpret task instructions, execute arbitrary code, or claim tasks succeeded.

Start the stack locally with `docker compose up --build -d`, then apply migrations with `docker compose exec api python -m app.migrate`. The worker runs as a separate process and restarts automatically under Compose.

Remaining infrastructure work: provider adapters, an autonomous task loop, hardened production sandboxing, artifact/blob storage, worker heartbeat/metrics, retry and dead-letter policy, and production deployment. Railway provisioning remains blocked by the current workspace plan resource limit; no paid upgrade or unrelated project mutation has been made.


## HUN Agent Runtime v1 — Scoped identities and task claims

Migration `006_agent_runtime.sql` adds hashed agent credentials and append-only runtime audit records. No AI principal is automatically created or activated.

Founder-only identity controls (require a valid Founder session and an exact allowed `Origin`):

- `POST /v1/agents/provision` — create a new role-scoped principal and issue a random bearer token once. The plaintext token is never stored and cannot be retrieved later.
- `POST /v1/agents/{principal_key}/rotate` — invalidate the previous token and issue a replacement once.
- `POST /v1/agents/{principal_key}/revoke` — deactivate the principal and invalidate its credential.

Agent endpoints use `Authorization: Bearer <token>`:

- `GET /v1/agents/me` — inspect the authenticated principal.
- `GET /v1/agents/tasks/available` — list queued tasks assigned to that principal's role.
- `POST /v1/agents/tasks/{task_id}/claim` — atomically claim a role-matched queued task; records task and security audit events.
- `GET /v1/agents/tasks/{task_id}` — read only tasks assigned to the authenticated role.
- `POST /v1/agents/tasks/{task_id}/artifacts` — submit a bounded text result, plan, note, or reference to the active task-linked workspace. Submission moves the task to `review` for Founder review; source-code artifacts and privileged actions are not enabled.

All nine AI roles receive only the `work.read` baseline needed to discover their assigned work. Other capabilities remain role-specific and the policy evaluator denies unknown actions. The agent API does not grant Founder authority. Store bearer credentials only in a secret manager; never place them in GitHub, workspace artifacts, logs, or client-side public variables.

This milestone provides service identity, role-scoped task access, valid task claiming, bounded result submission to a task-linked workspace, credential rotation/revocation, and audit records. All nine roles can read assigned work and submit bounded results; specialist capabilities remain separately restricted. It does not yet connect an LLM provider or autonomously select and execute task plans. A claimed task is marked `running` but is not evidence that work has been performed. Provider adapters, approval-token enforcement, and runtime monitoring remain future milestones. Isolated Python execution is described in the later Execution Engine section.

Run `docker compose exec api python -m app.migrate` to apply migrations, and `cd services/api && pytest` to run the API test suite.


## HUN Execution Engine v1 — Isolated Python Sandbox

The API exposes POST /v1/sandbox/execute for authenticated ai_code and ai_test principals. A request must reference a task currently running for that principal's role and an active task-linked workspace. The result is stored as a workspace artifact and recorded in the agent runtime audit.

The sandbox runs as a separate Docker service connected to the API only through a Unix-domain socket on a shared named volume. It has **no network**, no database/Redis/provider credentials, no Docker socket, a read-only root filesystem, a bounded tmpfs, dropped Linux capabilities, no-new-privileges, and container CPU/memory/PID limits. Each program runs as a distinct unprivileged UID in a private temporary directory. Python is launched in isolated mode with site imports disabled; there is no separate shell-command API, package installation, file-upload API, or outbound network access. Submitted Python can use the standard library inside the constrained container.

Current limits: Python source up to 50,000 characters; five-second wall-clock timeout; three-second CPU limit; 256 MiB per-process address-space limit; 1 MiB per-file output limit; 8,000 characters each for captured stdout/stderr; four concurrent jobs; sandbox container memory 384 MiB, CPU 0.75, and 64 processes. Results are stored in the linked workspace.

**Security boundary:** this is a constrained Docker-container sandbox baseline, not a formal hostile multi-tenant boundary. Do not expose it to arbitrary public/customer code. Before HUN Open accepts untrusted code, harden with a dedicated runtime such as gVisor/Kata/Firecracker, per-job containers or microVMs, stronger syscall policy, independent quotas, and external security review. CI builds and starts the sandbox container and verifies a non-root execution UID, no outbound network, read-only root filesystem, hidden sandbox control socket, enforced wall-clock timeout, API contracts, and role policy. This does not prove resistance to kernel/container escapes.

Start locally with docker compose up --build -d. The API waits for the sandbox socket health check. A Founder must first create an active workspace linked to the task; then the assigned Code/Test agent can submit Python source to the sandbox endpoint. Apply database migrations with docker compose exec api python -m app.migrate before using the API.
