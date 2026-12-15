import os
from pathlib import Path
import psycopg

def main():
    dsn = os.environ.get("DATABASE_URL", "").replace("postgresql+psycopg://", "postgresql://", 1)
    if not dsn:
        raise SystemExit("DATABASE_URL is required")
    migrations_dir = Path(__file__).parent / "migrations"
    migrations = sorted(migrations_dir.glob("[0-9][0-9][0-9]_*.sql"))
    if not migrations:
        raise SystemExit("No SQL migrations found")
    with psycopg.connect(dsn) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS hun_schema_migrations (
                version TEXT PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
        """)
        for migration_path in migrations:
            version = migration_path.name
            exists = conn.execute(
                "SELECT 1 FROM hun_schema_migrations WHERE version = %s", (version,)
            ).fetchone()
            if exists:
                continue
            sql = migration_path.read_text(encoding="utf-8")
            conn.execute(sql)
            conn.execute(
                "INSERT INTO hun_schema_migrations (version) VALUES (%s)", (version,)
            )
            print(f"Applied {version}")
    print("HUN database migrations complete.")

if __name__ == "__main__":
    main()
