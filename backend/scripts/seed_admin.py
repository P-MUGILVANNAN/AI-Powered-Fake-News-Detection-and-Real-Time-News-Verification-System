"""Seed the initial Administrator account using environment variables.

Usage:
    python -m scripts.seed_admin
"""

import sys
from werkzeug.security import generate_password_hash

from config import Config
from database import ensure_indexes, init_db
from repositories.user_repository import create_user, find_user_by_email
from validators.common import validate_email, validate_password_strength


def main():
    email_raw = Config.ADMIN_EMAIL
    password_raw = Config.ADMIN_PASSWORD

    if not email_raw or not password_raw:
        print(
            "ERROR: ADMIN_EMAIL and ADMIN_PASSWORD must be set in backend/.env before seeding.",
            file=sys.stderr,
        )
        sys.exit(1)

    ok_email, normalized_email = validate_email(email_raw)
    if not ok_email:
        print(f"ERROR: Invalid ADMIN_EMAIL: {normalized_email}", file=sys.stderr)
        sys.exit(1)

    ok_pw, pw_err = validate_password_strength(password_raw)
    if not ok_pw:
        print(f"ERROR: Weak ADMIN_PASSWORD: {pw_err}", file=sys.stderr)
        sys.exit(1)

    db = init_db(Config.MONGO_URI, Config.MONGO_DB_NAME)
    ensure_indexes(db)

    existing = find_user_by_email(normalized_email)
    if existing:
        if existing.get("role") != "admin":
            db.users.update_one({"_id": existing["_id"]}, {"$set": {"role": "admin", "isActive": True}})
            print(f"[VerifiAI] Updated existing account '{normalized_email}' to Admin role.")
        else:
            print(f"[VerifiAI] Admin account '{normalized_email}' already exists.")
        return

    pw_hash = generate_password_hash(password_raw, method="pbkdf2:sha256")
    create_user(
        full_name="System Administrator",
        email=normalized_email,
        password_hash=pw_hash,
        role="admin",
    )
    print(f"[VerifiAI] Created Admin account '{normalized_email}'.")


if __name__ == "__main__":
    main()
