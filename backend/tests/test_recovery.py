from datetime import datetime, timedelta, timezone

import pytest

from backend.app.engine.recovery import (
    CheckStatus,
    DatasetEvidence,
    RecoveryError,
    RecoveryPolicy,
    RelationshipRule,
    verify_recovery,
)


NOW = datetime(
    2026, 12, 26,
    tzinfo=timezone.utc,
)


def dataset(
    rows,
    dataset_id="candidate",
    columns=("id", "name"),
    snapshot_at=NOW,
):
    return DatasetEvidence(
        dataset_id=dataset_id,
        columns=columns,
        records=tuple(rows),
        snapshot_at=snapshot_at,
    )


def row(identifier, name="Demo Customer"):
    return {
        "id": identifier,
        "name": name,
    }


def run(
    candidate,
    policy=None,
    references=None,
):
    if policy is None:
        policy = RecoveryPolicy(
            key_columns=("id",),
            required_values=("name",),
        )

    return verify_recovery(
        dataset=candidate,
        policy=policy,
        evaluated_at=NOW,
        references=references,
    )


def checks(result):
    return {
        check.check_id: check
        for check in result.checks
    }


def relationship(mode):
    return RelationshipRule(
        id=mode,
        mode=mode,
        local_columns=("id",),
        reference_dataset_id="reference",
        reference_columns=("id",),
    )


def test_valid_recovery_dataset():
    candidate = dataset([
        row("C001"),
        row("C002"),
    ])

    reference = dataset(
        [row("C001"), row("C002")],
        dataset_id="reference",
    )

    policy = RecoveryPolicy(
        key_columns=("id",),
        required_values=("name",),
        minimum_rows=2,
        relationships=(
            relationship("reference_integrity"),
            relationship("expected_coverage"),
        ),
        max_snapshot_age_minutes=60,
    )

    result = run(
        candidate,
        policy,
        {"reference": reference},
    )

    assert result.overall_status == CheckStatus.PASS

    assert result.passed_checks == 7
    assert result.failed_checks == 0
    assert result.unknown_checks == 0


def test_missing_required_column():
    candidate = dataset(
        [{"id": "C001"}],
        columns=("id",),
    )

    result = run(candidate)

    assert result.overall_status == CheckStatus.FAIL

    assert checks(result)["schema"].status == (
        CheckStatus.FAIL
    )


def test_empty_recovery_dataset():
    result = run(dataset([]))

    assert result.overall_status == CheckStatus.FAIL

    assert checks(result)["minimum_rows"].status == (
        CheckStatus.FAIL
    )


def test_blank_required_values():
    result = run(
        dataset([
            row("C001", ""),
            row("C002", "   "),
            row("C003", None),
        ])
    )

    check = checks(result)["required_values"]

    assert check.issue_count == 3

    assert check.sample_row_numbers == (1, 2, 3)


def test_duplicate_composite_key():
    candidate = dataset(
        [
            {"id": "C001", "branch": "A"},
            {"id": "C001", "branch": "B"},
            {"id": "C001", "branch": "A"},
        ],
        columns=("id", "branch"),
    )

    result = run(
        candidate,
        RecoveryPolicy(
            key_columns=("id", "branch"),
        ),
    )

    check = checks(result)["unique_key"]

    assert check.status == CheckStatus.FAIL
    assert check.issue_count == 1
    assert check.sample_row_numbers == (3,)


def test_missing_identifier():
    result = run(
        dataset([row(None)])
    )

    check = checks(result)["unique_key"]

    assert check.status == CheckStatus.FAIL
    assert check.issue_count == 1


def test_unmatched_reference_identifier():
    candidate = dataset([
        row("C001"),
        row("C999"),
    ])

    reference = dataset(
        [row("C001")],
        dataset_id="reference",
    )

    policy = RecoveryPolicy(
        key_columns=("id",),
        relationships=(
            relationship("reference_integrity"),
        ),
    )

    result = run(
        candidate,
        policy,
        {"reference": reference},
    )

    check = checks(result)[
        "relationship:reference_integrity"
    ]

    assert check.status == CheckStatus.FAIL
    assert check.sample_row_numbers == (2,)


def test_incomplete_expected_record_coverage():
    candidate = dataset([
        row("C001"),
    ])

    reference = dataset(
        [
            row("C001"),
            row("C002"),
        ],
        dataset_id="reference",
    )

    policy = RecoveryPolicy(
        key_columns=("id",),
        relationships=(
            relationship("expected_coverage"),
        ),
    )

    result = run(
        candidate,
        policy,
        {"reference": reference},
    )

    check = checks(result)[
        "relationship:expected_coverage"
    ]

    assert check.status == CheckStatus.FAIL
    assert check.issue_count == 1
    assert check.sample_dataset_id == "reference"
    assert check.sample_row_numbers == (2,)


def test_missing_reference_evidence():
    policy = RecoveryPolicy(
        key_columns=("id",),
        relationships=(
            relationship("expected_coverage"),
        ),
    )

    result = run(
        dataset([row("C001")]),
        policy,
    )

    assert result.overall_status == CheckStatus.UNKNOWN


def test_invalid_reference_evidence():
    reference = dataset(
        [
            row("C001"),
            row("C001"),
        ],
        dataset_id="reference",
    )

    policy = RecoveryPolicy(
        key_columns=("id",),
        relationships=(
            relationship("expected_coverage"),
        ),
    )

    result = run(
        dataset([row("C001")]),
        policy,
        {"reference": reference},
    )

    assert result.overall_status == CheckStatus.UNKNOWN


def test_stale_snapshot():
    candidate = dataset(
        [row("C001")],
        snapshot_at=NOW - timedelta(hours=3),
    )

    result = run(
        candidate,
        RecoveryPolicy(
            key_columns=("id",),
            max_snapshot_age_minutes=60,
        ),
    )

    assert result.overall_status == CheckStatus.FAIL


def test_missing_snapshot_timestamp():
    candidate = dataset(
        [row("C001")],
        snapshot_at=None,
    )

    result = run(
        candidate,
        RecoveryPolicy(
            key_columns=("id",),
            max_snapshot_age_minutes=60,
        ),
    )

    assert result.overall_status == CheckStatus.UNKNOWN


def test_future_snapshot():
    candidate = dataset(
        [row("C001")],
        snapshot_at=NOW + timedelta(minutes=10),
    )

    result = run(
        candidate,
        RecoveryPolicy(
            key_columns=("id",),
            max_snapshot_age_minutes=60,
        ),
    )

    assert result.overall_status == CheckStatus.FAIL


def test_failure_takes_priority_over_unknown():
    candidate = dataset(
        [row(None)],
        snapshot_at=None,
    )

    policy = RecoveryPolicy(
        key_columns=("id",),
        max_snapshot_age_minutes=60,
    )

    result = run(candidate, policy)

    assert result.failed_checks == 1
    assert result.unknown_checks == 1
    assert result.overall_status == CheckStatus.FAIL


def test_self_reference_rejected():
    policy = RecoveryPolicy(
        key_columns=("id",),
        relationships=(
            RelationshipRule(
                id="self",
                mode="expected_coverage",
                local_columns=("id",),
                reference_dataset_id="candidate",
                reference_columns=("id",),
            ),
        ),
    )

    with pytest.raises(RecoveryError):
        run(
            dataset([row("C001")]),
            policy,
        )


def test_timezone_required():
    with pytest.raises(RecoveryError):
        verify_recovery(
            dataset=dataset([row("C001")]),
            policy=RecoveryPolicy(
                key_columns=("id",),
            ),
            evaluated_at=datetime(2026, 12, 26),
        )


def test_sample_rows_are_bounded():
    candidate = dataset([
        row(str(index), "")
        for index in range(40)
    ])

    result = run(candidate)

    check = checks(result)["required_values"]

    assert check.issue_count == 40
    assert len(check.sample_row_numbers) == 20


def test_identifiers_compared_exactly():
    reference = dataset(
        [row("C001")],
        dataset_id="reference",
    )

    policy = RecoveryPolicy(
        key_columns=("id",),
        relationships=(
            relationship("expected_coverage"),
        ),
    )

    result = run(
        dataset([row(" C001")]),
        policy,
        {"reference": reference},
    )

    assert result.overall_status == CheckStatus.FAIL
