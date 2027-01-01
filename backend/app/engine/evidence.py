from datetime import datetime, timedelta

from backend.app.engine.dependency import Availability
from backend.app.engine.recovery import CheckStatus


def resolve_recovery_state(
    *,
    status: CheckStatus,
    verified_at: datetime,
    evaluated_at: datetime,
    max_evidence_age_minutes: int,
    manifest_matches: bool,
    snapshot_at: datetime | None = None,
    max_snapshot_age_minutes: int | None = None,
) -> tuple[Availability, str]:

    if not manifest_matches:
        return (
            Availability.UNKNOWN,
            "Stored evidence cannot be matched to "
            "the imported dataset manifests.",
        )

    if (
        verified_at.utcoffset() is None
        or evaluated_at.utcoffset() is None
    ):
        return (
            Availability.UNKNOWN,
            "Evidence timestamps are not timezone-aware.",
        )

    verification_age = evaluated_at - verified_at

    if verification_age < timedelta(0):
        return (
            Availability.UNKNOWN,
            "Verification timestamp is in the future.",
        )

    if verification_age > timedelta(
        minutes=max_evidence_age_minutes
    ):
        return (
            Availability.UNKNOWN,
            "Verification evidence has expired. "
            "A new verification run is required.",
        )

    if status == CheckStatus.FAIL:
        return (
            Availability.UNAVAILABLE,
            "The dataset failed the selected recovery policy.",
        )

    if status == CheckStatus.UNKNOWN:
        return (
            Availability.UNKNOWN,
            "Recovery verification was inconclusive.",
        )

    if max_snapshot_age_minutes is not None:

        if (
            snapshot_at is None
            or snapshot_at.utcoffset() is None
        ):
            return (
                Availability.UNKNOWN,
                "Declared snapshot timestamp is missing.",
            )

        snapshot_age = evaluated_at - snapshot_at

        if snapshot_age < timedelta(0):
            return (
                Availability.UNKNOWN,
                "Declared snapshot timestamp is in the future.",
            )

        if snapshot_age > timedelta(
            minutes=max_snapshot_age_minutes
        ):
            return (
                Availability.UNAVAILABLE,
                "Declared snapshot age now exceeds "
                "the recovery policy limit.",
            )

    return (
        Availability.AVAILABLE,
        "The dataset passed the selected recovery policy "
        "and the verification remains within its age limit. "
        "This is modelled data usability, not verified "
        "live operational recovery.",
    )
