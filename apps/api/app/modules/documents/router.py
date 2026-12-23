from __future__ import annotations

import asyncio

from fastapi import APIRouter, Request, UploadFile
from pydantic import BaseModel

from app.api.deps import DbSession, SettingsDep
from app.core.errors import AppError, ErrorResponse, PayloadTooLarge, RateLimited
from app.core.rate_limit import RateLimiter
from app.modules.auth.deps import CurrentUser
from app.modules.auth.service import personal_workspace
from app.modules.documents.extract import DocumentFormat, ExtractionError, extract
from app.modules.plans.metering import consume
from app.modules.plans.plans import Metric

router = APIRouter(prefix="/documents", tags=["documents"])


class DocumentOut(BaseModel):
    filename: str
    format: DocumentFormat
    text: str
    characters: int
    pages: int | None
    warnings: list[str]


class DocumentRejected(AppError):
    status_code = 422
    code = "document_rejected"


@router.post(
    "/extract",
    response_model=DocumentOut,
    responses={
        401: {"model": ErrorResponse},
        413: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
    },
)
async def extract_document(
    file: UploadFile, request: Request, user: CurrentUser, settings: SettingsDep, db: DbSession
) -> DocumentOut:
    """Extract the text of a .txt, .md, .docx or .pdf file. The file is not stored."""
    limiter: RateLimiter = request.app.state.optimize_limiter
    if not await limiter.hit(f"documents:{user.id}"):
        raise RateLimited("Too many uploads. Wait a moment and try again.")
    data = await file.read(settings.document_max_bytes + 1)
    if len(data) > settings.document_max_bytes:
        raise PayloadTooLarge(
            f"Files can be up to {settings.document_max_bytes // (1024 * 1024)} MB.",
            details={"max_bytes": settings.document_max_bytes},
        )
    filename = (file.filename or "document")[-200:]
    try:
        result = await asyncio.to_thread(extract, filename, data)
    except ExtractionError as exc:
        raise DocumentRejected(exc.message, code=exc.code) from exc
    await consume(db, await personal_workspace(db, user), Metric.DOCUMENT)
    if len(result.text) > settings.analyze_max_chars:
        raise PayloadTooLarge(
            f"This document has {len(result.text):,} characters of text; the editor takes up to "
            f"{settings.analyze_max_chars:,}. Split it and optimize it in parts.",
            details={"characters": len(result.text), "max_chars": settings.analyze_max_chars},
        )
    return DocumentOut(
        filename=filename,
        format=result.format,
        text=result.text,
        characters=len(result.text),
        pages=result.pages,
        warnings=result.warnings,
    )
