import hashlib

import pytest

from backend.app.engine.ingestion import (
    IngestionError,
    MAX_FILE_BYTES,
    MAX_ROWS,
    parse_csv,
)


def test_valid_csv():
    content = b"Customer ID,Email\nC-001,\n"

    result = parse_csv(content)

    assert result.columns == ["customer_id", "email"]
    assert result.row_count == 1
    assert result.records[0]["customer_id"] == "C-001"
    assert result.records[0]["email"] is None
    assert result.checksum == hashlib.sha256(
        content
    ).hexdigest()


def test_header_only():
    result = parse_csv(b"id,name\n")

    assert result.row_count == 0
    assert result.columns == ["id", "name"]


def test_quoted_field():
    result = parse_csv(b'id,name\n1,"Example, Ltd"\n')

    assert result.records[0]["name"] == "Example, Ltd"


def test_duplicate_columns():
    with pytest.raises(IngestionError):
        parse_csv(b"Customer ID,customer_id\n1,2\n")


def test_invalid_column_count():
    with pytest.raises(IngestionError):
        parse_csv(b"id,name\n1\n")


def test_empty_file():
    with pytest.raises(IngestionError):
        parse_csv(b"")


def test_invalid_encoding():
    with pytest.raises(IngestionError):
        parse_csv(b"\xff\xfe\xfd")


def test_malformed_csv():
    with pytest.raises(IngestionError):
        parse_csv(b'id,name\n1,"Incomplete\n')


def test_file_size_limit():
    with pytest.raises(IngestionError):
        parse_csv(b"x" * (MAX_FILE_BYTES + 1))


def test_row_limit():
    content = b"id\n" + b"1\n" * (MAX_ROWS + 1)

    with pytest.raises(IngestionError):
        parse_csv(content)
