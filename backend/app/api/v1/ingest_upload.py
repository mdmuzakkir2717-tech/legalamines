from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.ingested_message import IngestResponse
from app.services.ingestion.deduplicator import ingest_idempotent
from app.services.ingestion.normalizer import normalize_uploaded_file
from app.services.ingestion.storage import save_upload_to_local
from app.workers.pipeline_tasks import process_ingested_message

router = APIRouter(prefix="/v1/ingest", tags=["ingestion"])


@router.post("/upload", response_model=IngestResponse, status_code=status.HTTP_202_ACCEPTED)
async def ingest_upload(
    file: UploadFile = File(...),
    organization_id: str = Form("default_org"),
    idempotency_key: str | None = Form(None),
    sender_email: str | None = Form(None),
    subject: str | None = Form(None),
    body_text: str | None = Form(None),
    db: Session = Depends(get_db),
) -> IngestResponse:
    try:
        file_meta = await save_upload_to_local(organization_id, file)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    canonical = normalize_uploaded_file(
        organization_id=organization_id,
        file_meta=file_meta,
        idempotency_key=idempotency_key,
        sender_email=sender_email,
        subject=subject,
        body_text=body_text,
    )
    record, is_duplicate = ingest_idempotent(db, canonical)

    if not is_duplicate:
        process_ingested_message.delay(str(record.id))

    return IngestResponse(
        ingested_message_id=record.id,
        organization_id=record.organization_id,
        idempotency_key=record.idempotency_key,
        status=record.status,
        duplicate=is_duplicate,
        has_headers=record.has_headers,
    )