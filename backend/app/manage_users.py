import argparse
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.auth_models import (
    LoginSession,
    UserAccount,
)
from backend.app.auth_schemas import AccountCreate
from backend.app.auth_security import create_account
from backend.app.database import (
    Base,
    build_engine,
    get_database_url,
)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--email",
        required=True,
    )

    parser.add_argument(
        "--name",
        required=True,
    )

    args = parser.parse_args()

    password = getpass("New account password: ")
    confirmation = getpass("Confirm password: ")

    if password != confirmation:
        raise SystemExit("Passwords do not match.")

    try:
        payload = AccountCreate(
            email=args.email,
            display_name=args.name.strip(),
            password=password,
        )
    except ValidationError:
        raise SystemExit(
            "Invalid account details. Passwords must "
            "contain between 10 and 128 characters."
        )

    engine = build_engine(get_database_url())

    try:
        Base.metadata.create_all(
            bind=engine,
            tables=[
                UserAccount.__table__,
                LoginSession.__table__,
            ],
        )

        with Session(engine) as db:
            try:
                user = create_account(db, payload)

                print("Account created successfully.")
                print(f"User ID: {user.id}")
                print(f"Email: {user.email}")

            except IntegrityError:
                db.rollback()

                raise SystemExit(
                    "Account could not be created. "
                    "The email may already exist."
                )

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
