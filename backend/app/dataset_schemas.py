from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DatasetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workspace_id: str
    name: str
    source_system: str
    source_filename: str
    columns: list[str]
    original_columns: list[str]
    row_count: int
    size_bytes: int
    checksum: str
    snapshot_at: datetime | None
    imported_at: datetime


class DatasetRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    row_number: int
    data: dict[str, str | None]


class DatasetRecordsPage(BaseModel):
    dataset_id: str
    total: int
    offset: int
    limit: int
    records: list[DatasetRecordResponse]
