import os
import psycopg


def main():
    dsn = os.environ.get("DATABASE_URL", "").replace("postgresql+psycopg://", "postgresql://", 1)
    if not dsn:
        raise SystemExit("DATABASE_URL is required")
    migration_path = os.path.join(os.path.dirname(__file__), "migrations", "001_identity.sql")
    with open(migration_path, encoding="utf-8") as migration:
        sql = migration.read()
    with psycopg.connect(dsn) as conn:
        conn.execute(sql)
    print("HUN Identity migration applied.")


if __name__ == "__main__":
    main()
