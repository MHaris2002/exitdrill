import argparse

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.auth_models import UserAccount
from backend.app.database import (
    Base,
    build_engine,
    get_database_url,
)
from backend.app.membership_models import (
    WorkspaceMembership,
)
from backend.app.models import Workspace


def main():
    parser = argparse.ArgumentParser()

    commands = parser.add_subparsers(
        dest="command",
        required=True,
    )

    commands.add_parser("list")

    grant = commands.add_parser("grant")

    grant.add_argument(
        "--workspace-id",
        required=True,
    )

    grant.add_argument(
        "--email",
        required=True,
    )

    grant.add_argument(
        "--role",
        choices=["owner", "member"],
        required=True,
    )

    args = parser.parse_args()

    engine = build_engine(get_database_url())

    try:
        Base.metadata.create_all(
            bind=engine,
            tables=[
                WorkspaceMembership.__table__,
            ],
        )

        with Session(engine) as db:
            if args.command == "list":
                workspaces = db.scalars(
                    select(Workspace).order_by(
                        Workspace.created_at
                    )
                ).all()

                for workspace in workspaces:
                    print(
                        f"{workspace.id}  "
                        f"{workspace.name}"
                    )

                return

            workspace = db.get(
                Workspace,
                args.workspace_id,
            )

            user = db.scalar(
                select(UserAccount).where(
                    UserAccount.email
                    == args.email.casefold()
                )
            )

            if workspace is None:
                raise SystemExit(
                    "Workspace not found."
                )

            if user is None or not user.is_active:
                raise SystemExit(
                    "Active user account not found."
                )

            existing = db.get(
                WorkspaceMembership,
                (workspace.id, user.id),
            )

            if existing is not None:
                if existing.role == args.role:
                    print(
                        "Membership already exists."
                    )
                    return

                raise SystemExit(
                    "Membership already exists "
                    "with a different role."
                )

            membership = WorkspaceMembership(
                workspace_id=workspace.id,
                user_id=user.id,
                role=args.role,
            )

            db.add(membership)

            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                raise SystemExit(
                    "Unable to create membership."
                )

            print("Workspace membership granted.")
            print(f"Workspace: {workspace.name}")
            print(f"User: {user.email}")
            print(f"Role: {args.role}")

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
