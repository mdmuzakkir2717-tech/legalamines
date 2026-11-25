from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.ingested_message import DirectIngestRequest, IngestResponse
from app.services.ingestion.deduplicator import ingest_idempotent
from app.services.ingestion.normalizer import normalize_direct_payload
from app.workers.pipeline_tasks import process_ingested_message

router = APIRouter(prefix="/v1/ingest", tags=["ingestion"])


@router.post("/direct", response_model=IngestResponse, status_code=status.HTTP_202_ACCEPTED)
def ingest_direct(payload: DirectIngestRequest, db: Session = Depends(get_db)) -> IngestResponse:
    canonical = normalize_direct_payload(payload)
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