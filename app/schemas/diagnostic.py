from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DiagnosticPhotoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    report_id: int
    file_path: str
    caption: str | None
    position: int


class DiagnosticReportCreate(BaseModel):
    vehicle_id: int
    appointment_id: int | None = None
    km: int | None = Field(default=None, ge=0)
    entry_reason: str = ""
    findings: str = ""
    recommended_work: str = ""
    customer_notes: str = ""
    status: str = "draft"


class DiagnosticReportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_id: int
    appointment_id: int | None
    km: int | None
    entry_reason: str
    findings: str
    recommended_work: str
    customer_notes: str
    status: str
    created_at: datetime
    pdf_path: str | None
    photos: list[DiagnosticPhotoRead] = []


class PhotoReorderRequest(BaseModel):
    photo_ids: list[int]
