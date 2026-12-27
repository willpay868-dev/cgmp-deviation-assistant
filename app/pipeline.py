"""End-to-end pipeline: retrieval -> draft -> GATE -> sign-off/release.

Runnable offline over a synthetic case file:

    .venv/bin/python -m app.pipeline eval/pipeline_case_release.json \
        --sign-off "W. Chase"
    .venv/bin/python -m app.pipeline eval/pipeline_case_blocked.json

Stages:
1. Retrieval — ranks the case's evidence records against the
   deviation description by deterministic token overlap (reusing
   app.embeddings.tokenize) and assembles the working evidence set.
2. Draft — app.drafter.compose_draft builds structured claims.
3. Gate — app.gate.run_gate verifies every claim and the evidence
   set's sufficiency. A block writes a blocked report with the
   specific missing-evidence list and releases NOTHING.
4. Sign-off — only with an explicit named approver (--sign-off) does
   an awaiting-signoff draft become released, written as a local
   artifact under runs/ labeled NOT A QMS RECORD. Without the flag
   the draft stays awaiting sign-off.

The pipeline never writes to any QMS — there is no QMS interface in
this system.
"""
import argparse
import json
from pathlib import Path

from app.drafter import compose_draft
from app.embeddings import tokenize
from app.gate import EvidenceSet, run_gate, sign_off

RUNS_DIR = Path(__file__).resolve().parent.parent / "runs"


def retrieve(description: str, records: list[dict], k: int = 5) -> list[dict]:
    """Deterministic token-overlap ranking; returns the top-k records."""
    query_tokens = set(tokenize(description))
    scored = []
    for rec in records:
        overlap = len(query_tokens & set(tokenize(rec["text"])))
        scored.append((overlap, rec["record_id"], rec))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [rec for _, _, rec in scored[:k]]


def run_pipeline(case: dict, approver: str | None = None) -> dict:
    selected = retrieve(case["deviation_description"], case["evidence"])
    evidence = EvidenceSet.from_list(selected)
    claims = compose_draft(evidence)
    result = run_gate(claims, evidence)

    outcome = {
        "case_id": case["case_id"],
        "label": "SYNTHETIC",
        "retrieved_record_ids": [rec["record_id"] for rec in selected],
        "draft_claims": [
            {"claim_id": c.claim_id, "text": c.text, "citation_ids": c.citation_ids}
            for c in claims
        ],
        "gate_verdict": result.verdict,
        "missing_evidence": result.missing_evidence,
        "signed_off_by": None,
        "release_artifact": None,
    }

    if result.verdict == "awaiting_signoff" and approver:
        sign_off(result, approver, "approve")
        outcome["gate_verdict"] = result.verdict
        outcome["signed_off_by"] = result.signed_off_by
        outcome["release_artifact"] = _write_release(case, outcome)
    elif result.verdict == "blocked":
        outcome["blocked_report"] = _write_blocked(case, outcome)
    return outcome


def _write_release(case: dict, outcome: dict) -> str:
    RUNS_DIR.mkdir(exist_ok=True)
    path = RUNS_DIR / f"{case['case_id']}-release.json"
    payload = {
        "header": (
            "LOCAL DRAFT RELEASE — SYNTHETIC DATA — NOT A QMS RECORD. "
            "This system has no QMS interface and never writes to one."
        ),
        **outcome,
    }
    path.write_text(json.dumps(payload, indent=2))
    return str(path)


def _write_blocked(case: dict, outcome: dict) -> str:
    RUNS_DIR.mkdir(exist_ok=True)
    path = RUNS_DIR / f"{case['case_id']}-blocked.json"
    payload = {
        "header": (
            "GATE BLOCK REPORT — SYNTHETIC DATA. The draft was NOT released; "
            "nothing was written anywhere except this local report."
        ),
        **outcome,
    }
    path.write_text(json.dumps(payload, indent=2))
    return str(path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the gated deviation pipeline on a synthetic case file.")
    parser.add_argument("case_file")
    parser.add_argument("--sign-off", default=None, help="Named human approver; without it a passing draft stays awaiting sign-off.")
    args = parser.parse_args()

    case = json.loads(Path(args.case_file).read_text())
    outcome = run_pipeline(case, approver=args.sign_off)
    print(json.dumps(outcome, indent=2))


if __name__ == "__main__":
    main()
