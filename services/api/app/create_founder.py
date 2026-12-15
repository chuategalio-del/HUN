import argparse
import getpass
import os

import psycopg
from argon2 import PasswordHasher
from pydantic import EmailStr, TypeAdapter


def main():
    parser = argparse.ArgumentParser(description="Create the initial HUN Founder identity.")
    parser.add_argument("--email", required=True)
    args = parser.parse_args()

    email = TypeAdapter(EmailStr).validate_python(args.email).strip().lower()
    password = getpass.getpass("New Founder password (minimum 14 characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if len(password) < 14 or password != confirmation:
        raise SystemExit("Password confirmation failed or password is too short.")

    dsn = os.environ.get("DATABASE_URL", "").replace("postgresql+psycopg://", "postgresql://", 1)
    if not dsn:
        raise SystemExit("DATABASE_URL is required")
    password_hash = PasswordHasher().hash(password)

    with psycopg.connect(dsn) as conn:
        conn.execute(
            """
            INSERT INTO hun_users (email, password_hash, role)
            VALUES (%s, %s, 'founder')
            """,
            (email, password_hash),
        )
    print(f"Founder identity created for {email}. Keep the password in a password manager.")


if __name__ == "__main__":
    main()
