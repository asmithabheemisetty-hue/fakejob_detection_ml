import argparse
import getpass

from sqlalchemy.exc import IntegrityError

from backend.database import SessionLocal, initialize_database
from backend.models import Admin
from backend.security import hash_password


def main():
    parser = argparse.ArgumentParser(
        description="Create an admin account using an interactive password prompt."
    )
    parser.add_argument("--username", required=True)
    args = parser.parse_args()
    username = args.username.strip().lower()
    if not username or len(username) > 100:
        parser.error("Username must contain between 1 and 100 characters.")

    password = getpass.getpass("Admin password (12-72 UTF-8 bytes): ")
    confirmation = getpass.getpass("Confirm admin password: ")
    if password != confirmation:
        parser.error("Passwords do not match.")
    if len(password.encode("utf-8")) < 12 or len(password.encode("utf-8")) > 72:
        parser.error("Admin password must contain 12-72 UTF-8 bytes.")

    initialize_database()
    db = SessionLocal()
    try:
        if db.query(Admin).filter(Admin.username == username).first():
            parser.error(f"Admin account {username!r} already exists.")

        db.add(Admin(username=username, password_hash=hash_password(password)))
        db.commit()
    except IntegrityError:
        db.rollback()
        parser.error("Could not create admin; the username may already exist.")
    finally:
        db.close()

    print(f"Admin account {username!r} created.")


if __name__ == "__main__":
    main()
