from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Literal
from collections.abc import Mapping


MAX_SAMPLE_ROWS = 20
MAX_RELATIONSHIP_RULES = 20


class RecoveryError(ValueError):
    pass


class CheckStatus(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class DatasetEvidence:
    dataset_id: str
    columns: tuple[str, ...]
    records: tuple[dict[str, str | None], ...]
    snapshot_at: datetime | None = None


@dataclass(frozen=True)
class RelationshipRule:
    id: str

    mode: Literal[
        "reference_integrity",
        "expected_coverage",
    ]

    local_columns: tuple[str, ...]

    reference_dataset_id: str
    reference_columns: tuple[str, ...]


@dataclass(frozen=True)
class RecoveryPolicy:
    key_columns: tuple[str, ...]

    required_columns: tuple[str, ...] = ()
    required_values: tuple[str, ...] = ()

    minimum_rows: int = 1

    relationships: tuple[RelationshipRule, ...] = ()

    max_snapshot_age_minutes: int | None = None


@dataclass(frozen=True)
class CheckResult:
    check_id: str
    status: CheckStatus
    detail: str

    checked_count: int | None = None
    issue_count: int | None = None

    sample_row_numbers: tuple[int, ...] = ()
    sample_dataset_id: str | None = None


@dataclass(frozen=True)
class RecoveryResult:
    dataset_id: str
    evaluated_at: datetime
    overall_status: CheckStatus

    passed_checks: int
    failed_checks: int
    unknown_checks: int

    checks: tuple[CheckResult, ...]
    limitation: str


def is_blank(value: str | None) -> bool:
    return (
        not isinstance(value, str)
        or not value.strip()
    )


def extract_key(
    record: dict[str, str | None],
    columns: tuple[str, ...],
) -> tuple[str, ...] | None:

    values = tuple(
        record.get(column)
        for column in columns
    )

    if any(is_blank(value) for value in values):
        return None

    return tuple(str(value) for value in values)


def validate_columns(
    columns: tuple[str, ...],
    required: bool = False,
):
    if required and not columns:
        raise RecoveryError(
            "At least one column is required"
        )

    if any(
        not isinstance(column, str)
        or not column.strip()
        for column in columns
    ):
        raise RecoveryError(
            "Column names must be non-empty strings"
        )

    if len(set(columns)) != len(columns):
        raise RecoveryError(
            "Duplicate policy columns are not allowed"
        )


def validate_policy(
    dataset: DatasetEvidence | None,
    policy: RecoveryPolicy,
):
    validate_columns(
        policy.key_columns,
        required=True,
    )

    validate_columns(policy.required_columns)
    validate_columns(policy.required_values)

    if not 1 <= policy.minimum_rows <= 10000:
        raise RecoveryError(
            "Minimum rows must be between 1 and 10000"
        )

    if len(policy.relationships) > MAX_RELATIONSHIP_RULES:
        raise RecoveryError(
            "Too many relationship rules"
        )

    rule_ids = set()

    for rule in policy.relationships:

        if not rule.id.strip() or rule.id in rule_ids:
            raise RecoveryError(
                "Relationship rule IDs must be unique"
            )

        rule_ids.add(rule.id)

        if rule.mode not in (
            "reference_integrity",
            "expected_coverage",
        ):
            raise RecoveryError(
                "Unsupported relationship rule"
            )

        validate_columns(
            rule.local_columns,
            required=True,
        )

        validate_columns(
            rule.reference_columns,
            required=True,
        )

        if len(rule.local_columns) != len(
            rule.reference_columns
        ):
            raise RecoveryError(
                "Relationship key lengths must match"
            )

        if dataset is not None and rule.reference_dataset_id == dataset.dataset_id:
            raise RecoveryError(
                "A dataset cannot provide its own "
                "independent reference evidence"
            )

    if (
        policy.max_snapshot_age_minutes is not None
        and not 1 <= policy.max_snapshot_age_minutes <= 5256000
    ):
        raise RecoveryError(
            "Snapshot age limit is outside the supported range"
        )


def result_for_rows(
    check_id: str,
    detail: str,
    dataset_id: str,
    checked: int,
    bad_rows: list[int],
) -> CheckResult:

    return CheckResult(
        check_id=check_id,

        status=(
            CheckStatus.FAIL
            if bad_rows
            else CheckStatus.PASS
        ),

        detail=detail,
        checked_count=checked,
        issue_count=len(bad_rows),

        sample_row_numbers=tuple(
            bad_rows[:MAX_SAMPLE_ROWS]
        ),

        sample_dataset_id=dataset_id,
    )


def check_schema(
    dataset: DatasetEvidence,
    policy: RecoveryPolicy,
) -> CheckResult:

    required = (
        set(policy.required_columns)
        | set(policy.required_values)
        | set(policy.key_columns)
    )

    for rule in policy.relationships:
        required.update(rule.local_columns)

    missing = sorted(
        required - set(dataset.columns)
    )

    return CheckResult(
        check_id="schema",

        status=(
            CheckStatus.FAIL
            if missing
            else CheckStatus.PASS
        ),

        detail=(
            "Missing columns: " + ", ".join(missing)
            if missing
            else "All required columns are present."
        ),

        checked_count=len(required),
        issue_count=len(missing),
    )


def check_volume(
    dataset: DatasetEvidence,
    policy: RecoveryPolicy,
) -> CheckResult:

    count = len(dataset.records)

    shortage = max(
        0, policy.minimum_rows - count
    )

    return CheckResult(
        check_id="minimum_rows",

        status=(
            CheckStatus.FAIL
            if shortage
            else CheckStatus.PASS
        ),

        detail=(
            f"{count} records available; "
            f"{policy.minimum_rows} required."
        ),

        checked_count=count,
        issue_count=shortage,
    )


def check_required_values(
    dataset: DatasetEvidence,
    columns: tuple[str, ...],
) -> CheckResult:

    if not set(columns).issubset(dataset.columns):
        return CheckResult(
            "required_values",
            CheckStatus.UNKNOWN,
            "Required columns are missing.",
        )

    if not dataset.records:
        return CheckResult(
            "required_values",
            CheckStatus.UNKNOWN,
            "No candidate records to inspect.",
        )

    bad_rows = [
        index
        for index, record in enumerate(
            dataset.records, start=1
        )
        if any(
            is_blank(record.get(column))
            for column in columns
        )
    ]

    return result_for_rows(
        "required_values",
        "Records containing blank mandatory values.",
        dataset.dataset_id,
        len(dataset.records),
        bad_rows,
    )


def check_unique_key(
    dataset: DatasetEvidence,
    columns: tuple[str, ...],
) -> CheckResult:

    if not set(columns).issubset(dataset.columns):
        return CheckResult(
            "unique_key",
            CheckStatus.UNKNOWN,
            "Key columns are missing.",
        )

    if not dataset.records:
        return CheckResult(
            "unique_key",
            CheckStatus.UNKNOWN,
            "No candidate records to inspect.",
        )

    seen = set()
    bad_rows = []

    for index, record in enumerate(
        dataset.records, start=1
    ):
        key = extract_key(record, columns)

        if key is None or key in seen:
            bad_rows.append(index)
        else:
            seen.add(key)

    return result_for_rows(
        "unique_key",

        "Records with missing identifiers or "
        "duplicate identifiers after their first occurrence.",

        dataset.dataset_id,
        len(dataset.records),
        bad_rows,
    )


def check_relationship(
    dataset: DatasetEvidence,
    rule: RelationshipRule,
    references: Mapping[str, DatasetEvidence],
) -> CheckResult:

    check_id = f"relationship:{rule.id}"

    reference = references.get(
        rule.reference_dataset_id
    )

    if reference is None:
        return CheckResult(
            check_id,
            CheckStatus.UNKNOWN,
            "Reference evidence was not supplied.",
        )

    if reference.dataset_id != rule.reference_dataset_id:
        raise RecoveryError(
            "Reference dataset identity mismatch"
        )

    if not set(rule.local_columns).issubset(
        dataset.columns
    ):
        return CheckResult(
            check_id,
            CheckStatus.UNKNOWN,
            "Candidate relationship columns are missing.",
        )

    if not set(rule.reference_columns).issubset(
        reference.columns
    ):
        return CheckResult(
            check_id,
            CheckStatus.UNKNOWN,
            "Reference key columns are missing.",
        )

    if not reference.records:
        return CheckResult(
            check_id,
            CheckStatus.UNKNOWN,
            "Reference evidence contains no records.",
        )

    reference_index = {}

    for index, record in enumerate(
        reference.records, start=1
    ):
        key = extract_key(
            record,
            rule.reference_columns,
        )

        if key is None or key in reference_index:
            return CheckResult(
                check_id,
                CheckStatus.UNKNOWN,
                "Reference identifiers are missing "
                "or duplicated. Evidence is inconclusive.",
            )

        reference_index[key] = index

    if rule.mode == "reference_integrity":

        if not dataset.records:
            return CheckResult(
                check_id,
                CheckStatus.UNKNOWN,
                "No candidate records to inspect.",
            )

        bad_rows = [
            index
            for index, record in enumerate(
                dataset.records, start=1
            )
            if extract_key(
                record,
                rule.local_columns,
            ) not in reference_index
        ]

        return result_for_rows(
            check_id,

            "Candidate records with missing or unmatched "
            "reference identifiers.",

            dataset.dataset_id,
            len(dataset.records),
            bad_rows,
        )

    candidate_keys = {
        extract_key(record, rule.local_columns)
        for record in dataset.records
    }

    missing_reference_rows = [
        row_number
        for key, row_number in reference_index.items()
        if key not in candidate_keys
    ]

    return result_for_rows(
        check_id,

        "Expected reference records absent from "
        "the recovery dataset.",

        reference.dataset_id,
        len(reference.records),
        missing_reference_rows,
    )


def check_snapshot_age(
    dataset: DatasetEvidence,
    max_age_minutes: int,
    evaluated_at: datetime,
) -> CheckResult:

    snapshot = dataset.snapshot_at

    if (
        snapshot is None
        or snapshot.utcoffset() is None
    ):
        return CheckResult(
            "declared_snapshot_age",
            CheckStatus.UNKNOWN,
            "No timezone-aware snapshot timestamp supplied.",
        )

    age = evaluated_at - snapshot

    if age < timedelta(0):
        return CheckResult(
            "declared_snapshot_age",
            CheckStatus.FAIL,
            "Declared snapshot timestamp is in the future.",
        )

    within_limit = age <= timedelta(
        minutes=max_age_minutes
    )

    age_minutes = age.total_seconds() / 60

    return CheckResult(
        check_id="declared_snapshot_age",

        status=(
            CheckStatus.PASS
            if within_limit
            else CheckStatus.FAIL
        ),

        detail=(
            f"Declared snapshot age: {age_minutes:.2f} "
            f"minutes; limit: {max_age_minutes} minutes. "
            f"Timestamp provenance is not independently verified."
        ),
    )


def verify_recovery(
    dataset: DatasetEvidence,
    policy: RecoveryPolicy,
    evaluated_at: datetime,
    references: Mapping[
        str, DatasetEvidence
    ] | None = None,
) -> RecoveryResult:

    if evaluated_at.utcoffset() is None:
        raise RecoveryError(
            "Evaluation timestamp must include a timezone"
        )

    validate_policy(dataset, policy)

    references = references or {}

    checks = [
        check_schema(dataset, policy),
        check_volume(dataset, policy),
        check_unique_key(
            dataset,
            policy.key_columns,
        ),
    ]

    if policy.required_values:
        checks.append(
            check_required_values(
                dataset,
                policy.required_values,
            )
        )

    for rule in policy.relationships:
        checks.append(
            check_relationship(
                dataset,
                rule,
                references,
            )
        )

    if policy.max_snapshot_age_minutes is not None:
        checks.append(
            check_snapshot_age(
                dataset,
                policy.max_snapshot_age_minutes,
                evaluated_at,
            )
        )

    passed = sum(
        check.status == CheckStatus.PASS
        for check in checks
    )

    failed = sum(
        check.status == CheckStatus.FAIL
        for check in checks
    )

    unknown = sum(
        check.status == CheckStatus.UNKNOWN
        for check in checks
    )

    if failed:
        overall = CheckStatus.FAIL

    elif unknown:
        overall = CheckStatus.UNKNOWN

    else:
        overall = CheckStatus.PASS

    return RecoveryResult(
        dataset_id=dataset.dataset_id,
        evaluated_at=evaluated_at,
        overall_status=overall,

        passed_checks=passed,
        failed_checks=failed,
        unknown_checks=unknown,

        checks=tuple(checks),

        limitation=(
            "Results evaluate the supplied data against "
            "the configured recovery policy. Passing checks "
            "does not establish live system recovery, "
            "reference independence, timestamp authenticity "
            "or complete operational readiness."
        ),
    )
