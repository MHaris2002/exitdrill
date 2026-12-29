import argparse

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from backend.app.audit_models import AuditEvent
from backend.app.auth_models import LoginSession
from backend.app.database import (
    build_engine,
    get_database_url,
)
from backend.app.security_event_models import (
    AccountSecurityEvent,
)


def cleanup(
    db: Session,
    now: datetime,
    days: int = 90,
    apply: bool = False,
) -> dict[str, int]:
    if not 30 <= days <= 3650:
        raise ValueError(
            "Retention must be between 30 and 3650 days."
        )

    cutoff = (
        now.astimezone(timezone.utc)
        - timedelta(days=days)
    ).isoformat(
        timespec="microseconds"
    ).replace("+00:00", "Z")

    targets = (
        (
            "expired_sessions",
            LoginSession,
            LoginSession.expires_at
            <= int(now.timestamp()),
        ),
        (
            "workspace_audit_events",
            AuditEvent,
            AuditEvent.occurred_at < cutoff,
        ),
        (
            "account_security_events",
            AccountSecurityEvent,
            AccountSecurityEvent.occurred_at < cutoff,
        ),
    )

    counts = {}

    for label, model, condition in targets:
        counts[label] = db.scalar(
            select(func.count())
            .select_from(model)
            .where(condition)
        ) or 0

        if apply:
            db.execute(
                delete(model).where(condition)
            )

    return counts


def main():
    parser = argparse.ArgumentParser(
        description="ExitDrill database maintenance"
    )

    parser.add_argument(
        "--days",
        type=int,
        default=90,
        help="Audit retention period in days.",
    )

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Permanently delete eligible records.",
    )

    args = parser.parse_args()

    if not 30 <= args.days <= 3650:
        parser.error(
            "--days must be between 30 and 3650."
        )

    engine = build_engine(
        get_database_url()
    )

    try:
        with Session(engine) as db:
            counts = cleanup(
                db,
                datetime.now(timezone.utc),
                days=args.days,
                apply=args.apply,
            )

            if args.apply:
                db.commit()

            print(
                "DELETE APPLIED"
                if args.apply
                else "DRY RUN — no records deleted"
            )

            print(
                f"Audit retention: {args.days} days"
            )

            for name, count in counts.items():
                print(f"{name}: {count}")

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
