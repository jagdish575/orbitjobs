"""Operator commands. Usage: python -m app.cli create-admin --email you@example.com"""

import argparse
import getpass
import sys

from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.core.security import hash_password, validate_password_strength
from app.models import Role, User, UserRole
from app.services.audit import audit
from app.services.auth import find_user, now


def create_admin(db: Session, *, email: str, full_name: str, password: str) -> User:
    email = email.strip().lower()
    validate_password_strength(password, email=email)
    user = find_user(db, email)
    if user is None:
        user = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password(password),
            email_verified_at=now(),
        )
        db.add(user)
    for role in (Role.admin, Role.super_admin):
        if role.value not in user.role_names:
            user.roles.append(UserRole(role=role))
    db.flush()
    audit(
        db, "admin.create", actor_id=None, target_type="user", target_id=str(user.id), source="cli"
    )
    return user


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    ca = sub.add_parser("create-admin", help="Create or promote a super administrator")
    ca.add_argument("--email", required=True)
    ca.add_argument("--name", default="Administrator")
    args = parser.parse_args(argv)

    if args.command == "create-admin":
        password = getpass.getpass("Password: ")
        if password != getpass.getpass("Repeat password: "):
            print("Passwords do not match.", file=sys.stderr)
            return 1
        with SessionLocal() as db:
            try:
                user = create_admin(db, email=args.email, full_name=args.name, password=password)
            except ValueError as err:
                print(str(err), file=sys.stderr)
                return 1
            db.commit()
            print(f"Super administrator ready: {user.email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
