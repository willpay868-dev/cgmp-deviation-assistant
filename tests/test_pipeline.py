"""End-to-end pipeline tests + gate-eval harness reproduction.

Runs the real pipeline over the committed synthetic case files and
the real gate-eval harness over the committed fixtures. No mocks.
"""
import json
from pathlib import Path

from app.pipeline import run_pipeline
from eval.run_gate_eval import evaluate, load_cases

ROOT = Path(__file__).resolve().parent.parent


def _load(name: str) -> dict:
    return json.loads((ROOT / "eval" / name).read_text())


def test_pipeline_release_case_releases_with_signoff():
    outcome = run_pipeline(_load("pipeline_case_release.json"), approver="W. Chase")
    assert outcome["gate_verdict"] == "released"
    assert outcome["signed_off_by"] == "W. Chase"
    assert outcome["missing_evidence"] == []
    assert len(outcome["draft_claims"]) == 5
    artifact = Path(outcome["release_artifact"])
    assert artifact.exists()
    payload = json.loads(artifact.read_text())
    assert "NOT A QMS RECORD" in payload["header"]


def test_pipeline_without_signoff_stays_awaiting():
    outcome = run_pipeline(_load("pipeline_case_release.json"))
    assert outcome["gate_verdict"] == "awaiting_signoff"
    assert outcome["release_artifact"] is None


def test_pipeline_blocked_case_blocks_and_writes_nothing_releaseable():
    outcome = run_pipeline(_load("pipeline_case_blocked.json"), approver="W. Chase")
    assert outcome["gate_verdict"] == "blocked"
    assert outcome["release_artifact"] is None
    missing = " ".join(outcome["missing_evidence"])
    assert "peak_temperature" in missing
    assert "excursion_window" in missing
    assert "required_limit" in missing


def test_gate_eval_harness_reproduces_measured_counts():
    summary = evaluate(load_cases())
    m = summary["metrics"]
    assert m["n_cases"] == 12
    assert m["gated"]["unsupported_claims_on_released"] == 0
    assert m["gated"]["claims_on_released"] == 20
    assert m["gated"]["abstention_recall_removed"] == 1.0
    assert m["gated"]["release_rate_complete"] == 1.0
    assert m["ungated"]["unsupported_claims_on_released"] == 4
    assert m["ungated"]["claims_on_released"] == 54
    assert m["ungated"]["abstention_recall_removed"] == 0.0
