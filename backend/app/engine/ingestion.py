import csv
import hashlib
import io
import re
import unicodedata
from dataclasses import dataclass


MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_ROWS = 10_000
MAX_COLUMNS = 100
MAX_CELL_CHARS = 20_000


class IngestionError(ValueError):
    """Raised when a business dataset cannot be safely parsed."""


@dataclass
class ParsedDataset:
    columns: list[str]
    original_columns: list[str]
    records: list[dict[str, str | None]]
    checksum: str

    @property
    def row_count(self) -> int:
        return len(self.records)


def normalise_column(name: str) -> str:
    name = unicodedata.normalize("NFKC", name)
    name = name.strip().casefold()
    return re.sub(r"\s+", "_", name)


def parse_csv(content: bytes) -> ParsedDataset:
    if not content:
        raise IngestionError("The uploaded file is empty.")

    if len(content) > MAX_FILE_BYTES:
        raise IngestionError("File exceeds the 5 MB size limit.")

    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise IngestionError(
            "The file must use UTF-8 encoding."
        ) from exc

    if "\x00" in decoded:
        raise IngestionError("Invalid null characters detected.")

    reader = csv.reader(
        io.StringIO(decoded, newline=""),
        strict=True,
    )

    try:
        original_columns = next(reader, None)

        if not original_columns:
            raise IngestionError("CSV header is missing.")

        if len(original_columns) > MAX_COLUMNS:
            raise IngestionError("Too many columns.")

        columns = [
            normalise_column(column)
            for column in original_columns
        ]

        if any(not column for column in columns):
            raise IngestionError("Empty column name detected.")

        if len(set(columns)) != len(columns):
            raise IngestionError(
                "Duplicate column names detected."
            )

        records = []

        for row in reader:
            if not row:
                continue

            if len(records) >= MAX_ROWS:
                raise IngestionError(
                    "Maximum record limit exceeded."
                )

            if len(row) != len(columns):
                raise IngestionError(
                    f"Invalid column count near line "
                    f"{reader.line_num}."
                )

            if any(len(cell) > MAX_CELL_CHARS for cell in row):
                raise IngestionError(
                    f"Cell length exceeds limit near line "
                    f"{reader.line_num}."
                )

            record = {
                column: value if value != "" else None
                for column, value in zip(columns, row)
            }

            records.append(record)

    except csv.Error as exc:
        raise IngestionError(
            f"Malformed CSV near line {reader.line_num}."
        ) from exc

    return ParsedDataset(
        columns=columns,
        original_columns=original_columns,
        records=records,
        checksum=hashlib.sha256(content).hexdigest(),
    )
