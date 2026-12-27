"""Tests for the deterministic gate (app/gate.py) and drafter.

No mocks: every test runs the real gate over real fixture evidence.
"""
import pytest

from app.drafter import compose_draft
from app.gate import Claim, EvidenceSet, missing_elements, run_gate, sign_off

TL = {
    "record_id": "TL-1",
    "record_type": "temperature_log",
    "text": (
        "SYNTHETIC temperature log for equipment AC-101, batch B-1042. "
        "Cycle started 02:10. Chamber temperature peaked at 118.4 °C at 02:31 "
        "against a required limit of 121.1 °C. Cycle aborted at 02:40. "
        "Duration outside limit: 16 minutes."
    ),
}
BR = {
    "record_id": "BR-1",
    "record_type": "batch_record",
    "text": (
        "SYNTHETIC batch record for batch B-1042, equipment AC-101. "
        "The load was quarantined and placed on hold pending QA disposition. "
        "The operator notified QA at 02:47. Deviation DEV-331 opened."
    ),
}


def complete_evidence() -> EvidenceSet:
    return EvidenceSet.from_list([TL, BR])


def supported_claims() -> list[Claim]:
    return [
        Claim("c1", "Equipment AC-101 processing batch B-1042 peaked at 118.4 °C.", ["TL-1"]),
        Claim("c2", "The required sterilization limit was 121.1 °C.", ["TL-1"]),
        Claim("c3", "The cycle was aborted at 02:40 after 16 minutes outside the limit.", ["TL-1"]),
        Claim("c4", "Batch B-1042 was quarantined and placed on hold.", ["BR-1"]),
        Claim("c5", "QA was notified at 02:47.", ["BR-1"]),
    ]


def test_complete_draft_passes_to_signoff():
    result = run_gate(supported_claims(), complete_evidence())
    assert result.verdict == "awaiting_signoff"
    assert result.missing_evidence == []


def test_signoff_releases():
    result = run_gate(supported_claims(), complete_evidence())
    sign_off(result, "W. Chase", "approve")
    assert result.verdict == "released"
    assert result.signed_off_by == "W. Chase"


def test_signoff_reject():
    result = run_gate(supported_claims(), complete_evidence())
    sign_off(result, "QA Reviewer", "reject")
    assert result.verdict == "rejected"


def test_blocked_draft_cannot_be_signed_off():
    claims = [Claim("c1", "Equipment AC-101 peaked at 118.4 °C.", ["TL-404"])]
    result = run_gate(claims, complete_evidence())
    assert result.verdict == "blocked"
    with pytest.raises(ValueError):
        sign_off(result, "W. Chase", "approve")


def test_signoff_requires_named_human():
    result = run_gate(supported_claims(), complete_evidence())
    with pytest.raises(ValueError):
        sign_off(result, "  ", "approve")


def test_fabricated_citation_blocks():
    claims = supported_claims()
    claims[0] = Claim("c1", claims[0].text, ["TL-9999"])
    result = run_gate(claims, complete_evidence())
    assert result.verdict == "blocked"
    assert any("TL-9999" in p for p in result.missing_evidence)


def test_uncited_claim_blocks():
    claims = supported_claims() + [Claim("c6", "QA was notified at 02:47.", [])]
    result = run_gate(claims, complete_evidence())
    assert result.verdict == "blocked"


def test_corrupted_value_blocks():
    claims = supported_claims()
    claims[0] = Claim("c1", "Equipment AC-101 processing batch B-1042 peaked at 119.8 °C.", ["TL-1"])
    result = run_gate(claims, complete_evidence())
    assert result.verdict == "blocked"
    assert any("119.8" in p for p in result.missing_evidence)


def test_fact_in_wrong_record_blocks():
    # 02:47 is in the batch record, not the temperature log it cites.
    claims = supported_claims()
    claims[4] = Claim("c5", "QA was notified at 02:47.", ["TL-1"])
    result = run_gate(claims, complete_evidence())
    assert result.verdict == "blocked"


def test_unverifiable_narrative_claim_blocks():
    claims = supported_claims() + [
        Claim("c6", "The excursion was caused by a steam supply failure.", ["TL-1"])
    ]
    result = run_gate(claims, complete_evidence())
    assert result.verdict == "blocked"
    assert any("unverifiable" in p for p in result.missing_evidence)


def test_missing_temperature_log_blocks_with_named_elements():
    evidence = EvidenceSet.from_list([BR])
    result = run_gate(supported_claims()[3:], evidence)
    assert result.verdict == "blocked"
    missing = set(missing_elements(evidence))
    assert {"peak_temperature", "excursion_window", "required_limit"} <= missing


def test_missing_batch_record_blocks_with_named_elements():
    evidence = EvidenceSet.from_list([TL])
    missing = set(missing_elements(evidence))
    assert {"disposition_action", "qa_notification"} <= missing


def test_drafter_output_passes_gate_on_complete_evidence():
    evidence = complete_evidence()
    claims = compose_draft(evidence)
    assert len(claims) == 5
    result = run_gate(claims, evidence)
    assert result.verdict == "awaiting_signoff"


def test_drafter_on_partial_evidence_is_blocked():
    evidence = EvidenceSet.from_list([BR])
    claims = compose_draft(evidence)
    assert len(claims) == 2
    result = run_gate(claims, evidence)
    assert result.verdict == "blocked"
