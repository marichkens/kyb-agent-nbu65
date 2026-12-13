"""HTTP API.

POST /checks              multipart: file (PDF), questionnaire (JSON, optional), as_of (YYYY-MM-DD, optional)
GET  /checks              recent checks
GET  /checks/{id}         full result (JSON)
GET  /checks/{id}/report  ?lang=uk|en&format=html|pdf
POST /checks/{id}/decision  the officer's decision (human in the loop)
"""

from __future__ import annotations

import json
import tempfile
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel

from app import __version__
from app.audit import Store
from app.extract.llm_extractor import ExtractionError
from app.extract.schema import Questionnaire
from app.pipeline import run_check
from app.report.render import to_html, to_pdf

app = FastAPI(title="KYB agent — NBU Regulation No.65", version=__version__)
store = Store()
MAX_BYTES = 20 * 1024 * 1024


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.post("/checks")
async def create_check(file: UploadFile = File(...), questionnaire: str | None = Form(None),
                       as_of: date | None = Form(None), extractor: str | None = Form(None)) -> dict:
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "file too large")
    if not data.startswith(b"%PDF"):
        raise HTTPException(415, "only PDF is accepted")
    q = None
    if questionnaire:
        try:
            q = Questionnaire.model_validate(json.loads(questionnaire))
        except Exception as e:
            raise HTTPException(422, f"invalid questionnaire: {e}") from e
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "input.pdf"
        path.write_bytes(data)
        try:
            result = run_check(path, as_of=as_of, questionnaire=q, extractor=extractor, file_name=file.filename)
        except ExtractionError as e:
            raise HTTPException(502, f"extraction failed, route to manual review: {e}") from e
    store.save(result)
    return {"id": result.id, "decision": result.verdict.decision, "risk_level": result.verdict.risk_level,
            "url": f"/checks/{result.id}"}


@app.get("/checks")
def list_checks(limit: int = 50) -> list[dict]:
    return store.list(limit)


@app.get("/checks/{check_id}")
def get_check(check_id: str) -> dict:
    r = store.get(check_id)
    if r is None:
        raise HTTPException(404, "not found")
    return r


@app.get("/checks/{check_id}/report")
def get_report(check_id: str, lang: Literal["uk", "en"] = "uk", format: Literal["html", "pdf"] = "html"):
    r = store.get(check_id)
    if r is None:
        raise HTTPException(404, "not found")
    if format == "pdf":
        return Response(to_pdf(r, lang), media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="kyb-{check_id}-{lang}.pdf"'})
    return HTMLResponse(to_html(r, lang))


class OfficerDecision(BaseModel):
    officer: str
    # unacceptable_risk: e.g. shell-company suspicion not refuted (Reg. 65, Annex 1 p. 8)
    decision: Literal["approve", "request_docs", "reject", "escalate", "unacceptable_risk"]
    comment: str = ""


@app.post("/checks/{check_id}/decision")
def record_decision(check_id: str, d: OfficerDecision) -> dict:
    if store.get(check_id) is None:
        raise HTTPException(404, "not found")
    store.record_decision(check_id, d.officer, d.decision, d.comment)
    return {"status": "recorded"}
