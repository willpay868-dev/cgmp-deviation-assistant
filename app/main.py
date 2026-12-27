"""cGMP Deviation Investigation Assistant — API.

LOCAL ONLY. No credentials are held by this project: the only live
LLM route is /generate, which calls Gemini through the Secure Vault
connector helper (see app/gemini_transport.py) and fails closed.
The /investigate endpoint returns the structured checklist *shape* the
real (future, separately approved) implementation will fill.
"""
from dotenv import load_dotenv
from fastapi import FastAPI
from pydantic import BaseModel

from app.generation import generate_answer, generation_config

load_dotenv()  # project .env (gitignored) — holds GEMINI_MODEL/DATABASE_URL, never a real API key

app = FastAPI(title="cGMP Deviation Investigation Assistant", version="0.1.0-stub")


class InvestigateRequest(BaseModel):
    deviation_description: str


class ReferenceCase(BaseModel):
    case_id: str
    summary: str
    similarity: float | None = None


class InvestigateResponse(BaseModel):
    status: str
    deviation_summary: str
    investigation_checklist: list[str]
    reference_cases: list[ReferenceCase]
    confidence_score: float | None
    note: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "cgmp-deviation-assistant", "mode": "stub-local-only"}


class GenerateRequest(BaseModel):
    prompt: str


@app.post("/generate")
def generate(req: GenerateRequest) -> dict:
    """Generation path (app/generation.py) — FAIL-CLOSED.

    Model comes from GEMINI_MODEL (gemini-3.5-flash, Will's pick
    Dec 22, 2026). Live calls go through the custom.google-gemini
    connector helper: Will's key is held by the Secure Vault and is
    never in this project. If the helper is unavailable or a call
    errors, this returns a stub/error dict and fabricates nothing.
    """
    return {"generation_config": generation_config(), **generate_answer(req.prompt)}


@app.post("/investigate", response_model=InvestigateResponse)
def investigate(req: InvestigateRequest) -> InvestigateResponse:
    """Placeholder — returns checklist shape only. No retrieval, no LLM."""
    return InvestigateResponse(
        status="stub",
        deviation_summary=req.deviation_description,
        investigation_checklist=[
            "Contain: stop/segregate affected material and record lot/batch identifiers",
            "Document: record who observed the deviation, when, and where (ALCOA+)",
            "Classify: assess product quality / patient safety impact",
            "Investigate: gather evidence before proposing any root cause",
            "Root cause: apply a structured method (e.g. 5 Whys / fishbone) to evidenced facts only",
            "CAPA: define corrective/preventive actions with owners and due dates",
            "Review: QA review and human sign-off before closure",
        ],
        reference_cases=[],
        confidence_score=None,
        note="STUB: no retrieval or LLM call was made. Synthetic/local development only.",
    )
