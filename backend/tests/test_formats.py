import hashlib
import io

import pytest
from backend.tests.authenticated_client import authenticated_client
from openpyxl import Workbook

from backend.app.engine import formats
from backend.app.engine.ingestion import IngestionError
from backend.app.engine.formats import (
    parse_dataset,
    parse_json,
    parse_xlsx,
)
from backend.app.main import create_app


def workbook_bytes(
    rows,
    second_sheet=False,
):
    workbook = Workbook()
    sheet = workbook.active

    for row in rows:
        sheet.append(row)

    if second_sheet:
        workbook.create_sheet("Extra Records")

    buffer = io.BytesIO()
    workbook.save(buffer)
    workbook.close()

    return buffer.getvalue()


def test_valid_json():
    content = (
        b'[{"Customer ID":"C-001",'
        b'"Balance":12.5,"Active":true,"Email":null}]'
    )

    result = parse_json(content)

    assert result.row_count == 1
    assert result.records[0]["customer_id"] == "C-001"
    assert result.records[0]["balance"] == "12.5"
    assert result.records[0]["active"] == "true"
    assert result.records[0]["email"] is None
    assert result.checksum == hashlib.sha256(
        content
    ).hexdigest()


def test_json_inconsistent_schema():
    with pytest.raises(IngestionError):
        parse_json(b'[{"id":1},{"name":"Demo"}]')


def test_json_duplicate_keys():
    with pytest.raises(IngestionError):
        parse_json(b'[{"id":1,"id":2}]')


def test_json_normalised_duplicate_columns():
    with pytest.raises(IngestionError):
        parse_json(
            b'[{"Customer ID":1,"customer_id":2}]'
        )


def test_json_nested_value():
    with pytest.raises(IngestionError):
        parse_json(b'[{"id":1,"details":{"name":"Demo"}}]')


def test_invalid_json():
    with pytest.raises(IngestionError):
        parse_json(b'[{"id":1}')


def test_empty_json():
    with pytest.raises(IngestionError):
        parse_json(b'[]')


def test_valid_xlsx():
    content = workbook_bytes([
        ["Customer ID", "Name", "Email"],
        ["C-001", "Demo Customer", None],
    ])

    result = parse_xlsx(content)

    assert result.row_count == 1
    assert result.columns == [
        "customer_id",
        "name",
        "email",
    ]
    assert result.records[0]["email"] is None


def test_multiple_worksheets():
    content = workbook_bytes(
        [["id"], [1]],
        second_sheet=True,
    )

    with pytest.raises(IngestionError):
        parse_xlsx(content)


def test_excel_formula_rejected():
    content = workbook_bytes([
        ["id", "value"],
        [1, "=SUM(1,2)"],
    ])

    with pytest.raises(IngestionError):
        parse_xlsx(content)


def test_invalid_xlsx():
    with pytest.raises(IngestionError):
        parse_xlsx(b"Not an Excel file")


def test_xlsx_archive_size_limit(monkeypatch):
    content = workbook_bytes([
        ["id"],
        [1],
    ])

    monkeypatch.setattr(
        formats,
        "MAX_XLSX_UNCOMPRESSED_BYTES",
        128,
    )

    with pytest.raises(IngestionError):
        parse_xlsx(content)


def test_csv_format_dispatch():
    result = parse_dataset(
        "CUSTOMERS.CSV",
        b"id,name\n1,Demo\n",
    )

    assert result.row_count == 1


@pytest.mark.parametrize(
    "filename,content",
    [
        (
            "customers.json",
            b'[{"id":"C-001","name":"Demo"}]',
        ),
        (
            "customers.xlsx",
            workbook_bytes([
                ["id", "name"],
                ["C-001", "Demo"],
            ]),
        ),
    ],
)
def test_multiformat_api_upload(
    tmp_path,
    filename,
    content,
):
    url = f"sqlite:///{tmp_path / 'formats.db'}"

    with authenticated_client(create_app(url)) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            json={"name": "Multi-format Demo"},
        ).json()

        workspace_id = workspace["id"]

        response = client.post(
            f"/api/v1/workspaces/{workspace_id}/datasets",
            files={
                "file": (
                    filename,
                    content,
                    "application/octet-stream",
                )
            },
            data={
                "name": "Customers",
                "source_system": "Demo CRM",
            },
        )

        assert response.status_code == 201

        dataset = response.json()

        assert dataset["row_count"] == 1

        records = client.get(
            f"/api/v1/workspaces/{workspace_id}/datasets/"
            f"{dataset['id']}/records"
        )

        assert records.status_code == 200
        assert (
            records.json()["records"][0]["data"]["id"]
            == "C-001"
        )
