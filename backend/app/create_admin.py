"""Run python -m app.create_admin from the backend after database setup."""
from getpass import getpass

from fastapi import HTTPException
from pydantic import ValidationError

from app.database import SessionLocal
from app.routers.auth import RegisterRequest, create_account


def main():
    """Use the registration checks to provision an administrator."""
    try:
        details = RegisterRequest(
            full_name=input("Full name: "),
            email=input("Email: "),
            password=getpass("Password (at least 8 characters): "),
            confirm_password=getpass("Confirm password: "),
        )
        with SessionLocal() as db:
            # The command supplies the role independently of user input.
            create_account(db, details, "ADMIN")
    except ValidationError:
        raise SystemExit("Check your name, email and password length.") from None
    except HTTPException as error:
        raise SystemExit(error.detail) from None
    print("Administrator created.")


if __name__ == "__main__":
    main()
