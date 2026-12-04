from fastapi import FastAPI
from app.api.v1.ingest_direct import router as ingest_direct_router
from app.api.v1.ingest_upload import router as ingest_upload_router
from app.db.session import Base, engine
import app.db.models

# For quick Step 1 local testing; switch to Alembic migrations as schema grows
Base.metadata.create_all(bind=engine)

app = FastAPI(title="legalamine - Step 1 Direct Ingestion")


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}


app.include_router(ingest_direct_router)
app.include_router(ingest_upload_router)