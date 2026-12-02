"""REST API v1: організації, документи, маршрут погодження, статистика."""

import hashlib
import os
import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from . import cache
from .config import get_settings
from .db import get_session
from .metrics import DOCUMENT_TRANSITIONS, DOCUMENTS_CREATED
from .models import Document, DocumentEvent, DocumentStatus, Organization
from .schemas import (
    ActionRequest,
    DocumentCreate,
    DocumentDetail,
    DocumentOut,
    OrganizationCreate,
    OrganizationCreated,
    OrganizationInfo,
    StatsOut,
)

router = APIRouter(prefix="/api/v1")

SessionDep = Annotated[Session, Depends(get_session)]

# Дозволені переходи скінченного автомата статусів документа.
TRANSITIONS: dict[str, tuple[set[DocumentStatus], DocumentStatus]] = {
    "submit": ({DocumentStatus.DRAFT, DocumentStatus.REJECTED}, DocumentStatus.IN_REVIEW),
    "approve": ({DocumentStatus.DRAFT, DocumentStatus.IN_REVIEW}, DocumentStatus.APPROVED),
    "reject": ({DocumentStatus.IN_REVIEW}, DocumentStatus.REJECTED),
}


def hash_api_key(api_key: str) -> str:
    return hashlib.sha256(api_key.encode()).hexdigest()


def current_org(
    session: SessionDep,
    x_api_key: Annotated[str | None, Header()] = None,
) -> OrganizationInfo:
    """Автентифікація орендаря за ключем API; результат кешується в Redis."""
    if not x_api_key:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Не передано заголовок X-API-Key")
    key_hash = hash_api_key(x_api_key)
    cache_key = f"org:key:{key_hash}"
    cached = cache.cache_get("org", cache_key)
    if cached:
        return OrganizationInfo(**cached)
    org = session.scalar(select(Organization).where(Organization.api_key_hash == key_hash))
    if org is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Невірний ключ API")
    info = OrganizationInfo(id=org.id, name=org.name)
    cache.cache_set(cache_key, info.model_dump(), get_settings().org_cache_ttl_seconds)
    return info


OrgDep = Annotated[OrganizationInfo, Depends(current_org)]


@router.post("/organizations", response_model=OrganizationCreated, status_code=status.HTTP_201_CREATED)
def create_organization(payload: OrganizationCreate, session: SessionDep) -> OrganizationCreated:
    api_key = secrets.token_urlsafe(32)
    org = Organization(name=payload.name.strip(), api_key_hash=hash_api_key(api_key))
    session.add(org)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Організація з такою назвою вже існує") from None
    return OrganizationCreated(id=org.id, name=org.name, api_key=api_key)


@router.get("/organizations/me", response_model=OrganizationInfo)
def get_my_organization(org: OrgDep) -> OrganizationInfo:
    return org


@router.post("/documents", response_model=DocumentDetail, status_code=status.HTTP_201_CREATED)
def create_document(payload: DocumentCreate, org: OrgDep, session: SessionDep) -> Document:
    last_seq = session.scalar(select(func.max(Document.seq)).where(Document.org_id == org.id)) or 0
    seq = last_seq + 1
    doc = Document(
        org_id=org.id,
        seq=seq,
        number=f"DOC-{seq:05d}",
        title=payload.title.strip(),
        doc_type=payload.doc_type,
        body=payload.body,
        author=payload.author.strip(),
    )
    doc.events.append(DocumentEvent(action="create", actor=doc.author))
    session.add(doc)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Конфлікт реєстраційного номера, повторіть запит") from None
    DOCUMENTS_CREATED.labels(doc.doc_type.value).inc()
    cache.cache_delete(f"stats:{org.id}")
    return doc


@router.get("/documents", response_model=list[DocumentOut])
def list_documents(
    org: OrgDep,
    session: SessionDep,
    status_filter: Annotated[DocumentStatus | None, Query(alias="status")] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Document]:
    stmt = select(Document).where(Document.org_id == org.id)
    if status_filter is not None:
        stmt = stmt.where(Document.status == status_filter)
    if q:
        stmt = stmt.where(Document.title.ilike(f"%{q}%"))
    stmt = stmt.order_by(Document.id.desc()).limit(limit).offset(offset)
    return list(session.scalars(stmt))


def _get_document(session: Session, org_id: str, document_id: int) -> Document:
    doc = session.scalar(
        select(Document)
        .options(selectinload(Document.events))
        .where(Document.id == document_id, Document.org_id == org_id)
    )
    if doc is None:
        # Чужий документ невідрізненний від неіснуючого — ізоляція орендарів.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Документ не знайдено")
    return doc


@router.get("/documents/{document_id}", response_model=DocumentDetail)
def get_document(document_id: int, org: OrgDep, session: SessionDep) -> Document:
    return _get_document(session, org.id, document_id)


def _transition(action: str, document_id: int, payload: ActionRequest, org: OrganizationInfo, session: Session):
    allowed_from, target = TRANSITIONS[action]
    doc = _get_document(session, org.id, document_id)
    if doc.status not in allowed_from:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Дія '{action}' недопустима для документа у статусі '{doc.status.value}'",
        )
    doc.status = target
    doc.events.append(DocumentEvent(action=action, actor=payload.actor.strip(), comment=payload.comment))
    session.commit()
    session.refresh(doc)
    DOCUMENT_TRANSITIONS.labels(action).inc()
    cache.cache_delete(f"stats:{org.id}")
    return doc


@router.post("/documents/{document_id}/submit", response_model=DocumentDetail)
def submit_document(document_id: int, payload: ActionRequest, org: OrgDep, session: SessionDep) -> Document:
    return _transition("submit", document_id, payload, org, session)


@router.post("/documents/{document_id}/approve", response_model=DocumentDetail)
def approve_document(document_id: int, payload: ActionRequest, org: OrgDep, session: SessionDep) -> Document:
    return _transition("approve", document_id, payload, org, session)


@router.post("/documents/{document_id}/reject", response_model=DocumentDetail)
def reject_document(document_id: int, payload: ActionRequest, org: OrgDep, session: SessionDep) -> Document:
    if not payload.comment.strip():
        raise HTTPException(422, "Для відхилення потрібен коментар")
    return _transition("reject", document_id, payload, org, session)


@router.get("/stats", response_model=StatsOut)
def get_stats(org: OrgDep, session: SessionDep) -> StatsOut:
    cache_key = f"stats:{org.id}"
    cached = cache.cache_get("stats", cache_key)
    if cached:
        return StatsOut(**cached, cached=True)
    rows = session.execute(
        select(Document.status, func.count()).where(Document.org_id == org.id).group_by(Document.status)
    ).all()
    by_status = {s.value: 0 for s in DocumentStatus}
    for doc_status, count in rows:
        by_status[DocumentStatus(doc_status).value] = count
    stats = {"total": sum(by_status.values()), "by_status": by_status}
    cache.cache_set(cache_key, stats, get_settings().cache_ttl_seconds)
    return StatsOut(**stats)
