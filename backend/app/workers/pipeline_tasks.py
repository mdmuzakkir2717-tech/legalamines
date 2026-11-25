from app.workers.celery_app import celery_app


@celery_app.task(name="pipeline.process_ingested_message")
def process_ingested_message(ingested_message_id: str) -> dict:
    """
    Step 1 placeholder worker task: confirms queue handoff works.
    Step 2 (OCR/forensics) and Step 3 (triage) will plug in here later.
    """
    return {"ingested_message_id": ingested_message_id, "step1_handoff": "received"}