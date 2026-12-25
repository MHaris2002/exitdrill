import hashlib
import io
import json
import math
import zipfile
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import PurePosixPath

from openpyxl import load_workbook

from backend.app.engine.ingestion import (
    IngestionError,
    ParsedDataset,
    MAX_FILE_BYTES,
    MAX_ROWS,
    MAX_COLUMNS,
    MAX_CELL_CHARS,
    normalise_column,
    parse_csv,
)


SUPPORTED_EXTENSIONS = {".csv", ".json", ".xlsx"}

MAX_XLSX_UNCOMPRESSED_BYTES = 25 * 1024 * 1024
MAX_XLSX_ENTRIES = 1000


def validate_content(content: bytes):
    if not content:
        raise IngestionError("The uploaded file is empty.")

    if len(content) > MAX_FILE_BYTES:
        raise IngestionError("File exceeds the 5 MB size limit.")


def validate_columns(original_columns: list[str]):
    if not original_columns:
        raise IngestionError("No columns detected.")

    if len(original_columns) > MAX_COLUMNS:
        raise IngestionError("Too many columns.")

    if any(
        not isinstance(column, str)
        or len(column) > MAX_CELL_CHARS
        for column in original_columns
    ):
        raise IngestionError("Invalid column name.")

    columns = [
        normalise_column(column)
        for column in original_columns
    ]

    if any(not column for column in columns):
        raise IngestionError("Empty column name detected.")

    if len(set(columns)) != len(columns):
        raise IngestionError("Duplicate column names detected.")

    return columns


def normalise_value(value):
    if value is None or value == "":
        return None

    if isinstance(value, bool):
        result = "true" if value else "false"

    elif isinstance(value, Decimal):
        if not value.is_finite():
            raise IngestionError("Non-finite number detected.")
        result = str(value)

    elif isinstance(value, float):
        if not math.isfinite(value):
            raise IngestionError("Non-finite number detected.")
        result = str(value)

    elif isinstance(value, (str, int, timedelta)):
        result = str(value)

    elif isinstance(value, (datetime, date, time)):
        result = value.isoformat()

    else:
        raise IngestionError(
            "Nested or unsupported data value detected."
        )

    if len(result) > MAX_CELL_CHARS:
        raise IngestionError("Cell length exceeds limit.")

    if "\x00" in result:
        raise IngestionError("Invalid null character detected.")

    return result


def reject_duplicate_keys(pairs):
    record = {}

    for key, value in pairs:
        if key in record:
            raise IngestionError(
                f"Duplicate JSON key: {key}"
            )
        record[key] = value

    return record


def reject_nonfinite(value):
    raise IngestionError("Non-finite JSON number detected.")


def parse_json(content: bytes) -> ParsedDataset:
    validate_content(content)

    try:
        decoded = content.decode("utf-8-sig")

        data = json.loads(
            decoded,
            object_pairs_hook=reject_duplicate_keys,
            parse_float=Decimal,
            parse_constant=reject_nonfinite,
        )

    except IngestionError:
        raise

    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise IngestionError(
            "Invalid JSON document."
        ) from exc

    if not isinstance(data, list) or not data:
        raise IngestionError(
            "JSON must contain a non-empty array of records."
        )

    if len(data) > MAX_ROWS:
        raise IngestionError("Maximum record limit exceeded.")

    if not all(isinstance(record, dict) for record in data):
        raise IngestionError(
            "Each JSON record must be an object."
        )

    original_columns = list(data[0].keys())
    columns = validate_columns(original_columns)

    expected_keys = set(original_columns)
    records = []

    for index, record in enumerate(data, start=1):
        if set(record.keys()) != expected_keys:
            raise IngestionError(
                f"Inconsistent JSON schema at record {index}."
            )

        records.append({
            normalised: normalise_value(record[original])
            for original, normalised in zip(
                original_columns,
                columns,
            )
        })

    return ParsedDataset(
        columns=columns,
        original_columns=original_columns,
        records=records,
        checksum=hashlib.sha256(content).hexdigest(),
    )


def validate_xlsx_archive(content: bytes):
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            entries = archive.infolist()

            if len(entries) > MAX_XLSX_ENTRIES:
                raise IngestionError(
                    "Workbook contains too many archive entries."
                )

            total_size = sum(
                entry.file_size for entry in entries
            )

            if total_size > MAX_XLSX_UNCOMPRESSED_BYTES:
                raise IngestionError(
                    "Expanded workbook exceeds size limit."
                )

            names = set()

            for entry in entries:
                path = PurePosixPath(entry.filename)

                if (
                    path.is_absolute()
                    or ".." in path.parts
                    or entry.filename in names
                    or entry.flag_bits & 1
                ):
                    raise IngestionError(
                        "Unsupported workbook archive structure."
                    )

                if entry.filename.lower().endswith("vbaproject.bin"):
                    raise IngestionError(
                        "Macro-enabled workbooks are unsupported."
                    )

                names.add(entry.filename)

    except zipfile.BadZipFile as exc:
        raise IngestionError(
            "Invalid XLSX archive."
        ) from exc


def worksheet_values(cells):
    values = []

    for cell in cells:
        if cell.data_type in {"f", "e"}:
            raise IngestionError(
                "Formula cells and spreadsheet errors "
                "are unsupported."
            )

        values.append(cell.value)

    while values and values[-1] is None:
        values.pop()

    return values


def parse_xlsx(content: bytes) -> ParsedDataset:
    validate_content(content)
    validate_xlsx_archive(content)

    workbook = None

    try:
        workbook = load_workbook(
            io.BytesIO(content),
            read_only=True,
            data_only=False,
            keep_links=False,
            keep_vba=False,
        )

        if (
            len(workbook.sheetnames) != 1
            or len(workbook.worksheets) != 1
        ):
            raise IngestionError(
                "Upload a workbook containing exactly one worksheet."
            )

        worksheet = workbook.worksheets[0]

        if (
            worksheet.max_column is not None
            and worksheet.max_column > MAX_COLUMNS
        ):
            raise IngestionError("Too many worksheet columns.")

        if (
            worksheet.max_row is not None
            and worksheet.max_row > MAX_ROWS + 1
        ):
            raise IngestionError("Too many worksheet rows.")

        worksheet.reset_dimensions()

        rows = worksheet.iter_rows()

        original_columns = worksheet_values(
            next(rows, ())
        )

        columns = validate_columns(original_columns)
        records = []

        for index, cells in enumerate(rows, start=2):
            if index > MAX_ROWS + 1:
                raise IngestionError(
                    "Maximum worksheet row limit exceeded."
                )

            values = worksheet_values(cells)

            if not values:
                continue

            if len(values) > len(columns):
                raise IngestionError(
                    f"Unexpected columns in worksheet row {index}."
                )

            values.extend(
                [None] * (len(columns) - len(values))
            )

            records.append({
                column: normalise_value(value)
                for column, value in zip(columns, values)
            })

        return ParsedDataset(
            columns=columns,
            original_columns=original_columns,
            records=records,
            checksum=hashlib.sha256(content).hexdigest(),
        )

    except IngestionError:
        raise

    except Exception as exc:
        raise IngestionError(
            "Invalid or unsupported XLSX workbook."
        ) from exc

    finally:
        if workbook is not None:
            workbook.close()


def parse_dataset(
    filename: str,
    content: bytes,
) -> ParsedDataset:
    extension = PurePosixPath(filename).suffix.lower()

    if extension == ".csv":
        return parse_csv(content)

    if extension == ".json":
        return parse_json(content)

    if extension == ".xlsx":
        return parse_xlsx(content)

    raise IngestionError("Unsupported file format.")
