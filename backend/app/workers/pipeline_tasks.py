import uuid

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db.models import AuditLog, IngestedMessage
from app.db.session import SessionLocal
from app.schemas.forensic_input import ForensicAnalysisResult
from app.services.forensic_ocr.header_forensic import analyse_headers
from app.services.forensic_ocr.processor import ForensicProcessor
from app.services.notifications.audit_logger import log_triage_decision, persist_audit_event
from app.services.triage.triage_service import run_triage_from_forensic_result
from app.workers.celery_app import celery_app


def _build_forensic_analysis_result(msg: IngestedMessage) -> ForensicAnalysisResult:
    header_data = msg.raw_headers if msg.has_headers else None
    email_text = "\n\n".join(part for part in (msg.subject, msg.body_text) if part).strip()

    if msg.attachments:
        raw_forensic = ForensicProcessor().process(
            file_path=msg.attachments[0].storage_path,
            message_id=str(msg.id),
            header_data=header_data,
        )
        payload = raw_forensic.model_dump(mode="json")
        extracted_text = payload.get("extracted_text") or email_text
        return ForensicAnalysisResult.model_validate(
            {
                "message_id": str(msg.id),
                "organization_id": msg.organization_id,
                "processing_status": payload.get("processing_status", "COMPLETED"),
                "header_analysis": payload.get("header_analysis", {}),
                "email_text": extracted_text,
                "attachments": payload.get("attachments", []),
                "warnings": payload.get("warnings", []),
            }
        )

    header = analyse_headers(header_data)
    return ForensicAnalysisResult.model_validate(
        {
            "message_id": str(msg.id),
            "organization_id": msg.organization_id,
            "processing_status": "COMPLETED" if email_text else "PARTIAL",
            "header_analysis": header.model_dump(mode="json") if hasattr(header, "model_dump") else header,
            "email_text": email_text,
            "attachments": [],
            "warnings": [] if email_text else ["No text found in direct message."],
        }
    )


@celery_app.task(name="pipeline.process_ingested_message")
def process_ingested_message(ingested_message_id: str) -> dict:
    db = SessionLocal()
    msg: IngestedMessage | None = None

    try:
        msg_uuid = uuid.UUID(ingested_message_id)
        msg = db.scalar(
            select(IngestedMessage)
            .options(selectinload(IngestedMessage.attachments))
            .where(IngestedMessage.id == msg_uuid)
        )
        if msg is None:
            return {"error": f"IngestedMessage {ingested_message_id} not found"}

        msg.status = "processing"
        db.commit()

        forensic_result = _build_forensic_analysis_result(msg)

        triage_result = run_triage_from_forensic_result(
            subject=msg.subject or "Legal Notice",
            forensic_result=forensic_result,
        )

        prev_hash = db.scalar(
            select(AuditLog.event_hash)
            .where(AuditLog.ingested_message_id == msg_uuid)
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(1)
        )
        audit_event = log_triage_decision(
            ingested_message_id=str(msg_uuid),
            result=triage_result,
            previous_hash=prev_hash,
        )
        persist_audit_event(db, audit_event)

        msg.status = "completed"
        db.commit()

        return {
            "ingested_message_id": str(msg.id),
            "status": msg.status,
            "forensics": forensic_result.model_dump(mode="json"),
            "triage": triage_result.model_dump(mode="json"),
        }
    except Exception:
        db.rollback()
        if msg is not None:
            msg.status = "failed"
            db.commit()
        raise
    finally:
        db.close()