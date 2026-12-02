"""Pydantic-схеми запитів та відповідей REST API."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from .models import DocumentStatus, DocumentType


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)


class OrganizationCreated(BaseModel):
    id: str
    name: str
    api_key: str = Field(description="Показується один раз; у БД зберігається лише SHA-256 хеш")


class OrganizationInfo(BaseModel):
    id: str
    name: str


class DocumentCreate(BaseModel):
    title: str = Field(min_length=3, max_length=300)
    doc_type: DocumentType
    body: str = Field(default="", max_length=20000)
    author: str = Field(min_length=2, max_length=120)


class ActionRequest(BaseModel):
    actor: str = Field(min_length=2, max_length=120)
    comment: str = Field(default="", max_length=2000)


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    action: str
    actor: str
    comment: str
    created_at: datetime


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: str
    title: str
    doc_type: DocumentType
    author: str
    status: DocumentStatus
    created_at: datetime
    updated_at: datetime


class DocumentDetail(DocumentOut):
    body: str
    events: list[EventOut]


class StatsOut(BaseModel):
    total: int
    by_status: dict[str, int]
    cached: bool = False
