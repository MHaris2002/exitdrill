from datetime import datetime, timedelta, timezone

from backend.app.engine.evidence import (
    resolve_recovery_state,
)

from backend.app.engine.dependency import Availability
from backend.app.engine.recovery import CheckStatus


NOW = datetime(
    2026, 12, 27,
    tzinfo=timezone.utc,
)


def test_expired_verification_is_unknown():

    state, _ = resolve_recovery_state(
        status=CheckStatus.PASS,
        verified_at=NOW - timedelta(hours=25),
        evaluated_at=NOW,
        max_evidence_age_minutes=1440,
        manifest_matches=True,
    )

    assert state == Availability.UNKNOWN


def test_snapshot_expires_after_verification():

    state, _ = resolve_recovery_state(
        status=CheckStatus.PASS,
        verified_at=NOW - timedelta(minutes=20),
        evaluated_at=NOW,
        max_evidence_age_minutes=1440,
        manifest_matches=True,
        snapshot_at=NOW - timedelta(minutes=70),
        max_snapshot_age_minutes=60,
    )

    assert state == Availability.UNAVAILABLE


def test_manifest_mismatch_is_unknown():

    state, _ = resolve_recovery_state(
        status=CheckStatus.PASS,
        verified_at=NOW,
        evaluated_at=NOW,
        max_evidence_age_minutes=1440,
        manifest_matches=False,
    )

    assert state == Availability.UNKNOWN
