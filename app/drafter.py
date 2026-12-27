"""Deterministic draft composer.

Builds a deviation-investigation draft (a list of structured claims)
from an evidence set, using fixed templates over facts extracted by
app/facts.py. No LLM: the same evidence always produces the same
draft, and the composer only asserts facts it found in the evidence —
so a complete evidence set yields a fully supported draft, and an
incomplete one yields a shorter draft that the gate then blocks on
the sufficiency check.

This stands in for the generation step so the end-to-end pipeline is
runnable offline and reproducible. The live Gemini path
(app/generation.py) is unchanged and separate; any draft from any
source enters the pipeline as structured claims and faces the same
gate.
"""
import re

from app.facts import extract_facts
from app.gate import Claim, EvidenceSet

_PEAK_RE = re.compile(r"peaked at\s+(-?\d+(?:\.\d+)?)\s*°\s*C", re.IGNORECASE)
_LIMIT_RE = re.compile(r"limit of\s+(-?\d+(?:\.\d+)?)\s*°\s*C", re.IGNORECASE)
_ABORT_RE = re.compile(r"aborted at\s+([01]\d|2[0-3]):([0-5]\d)", re.IGNORECASE)
_DURATION_RE = re.compile(r"(\d+(?:\.\d+)?)\s*minutes?\b", re.IGNORECASE)
_DISPOSITION_RE = re.compile(r"\b(quarantin\w*|segregat\w*|on hold)\b", re.IGNORECASE)
_QA_RE = re.compile(r"(notified|informed|alerted)\s+(QA|quality assurance)\b", re.IGNORECASE)


def _first(facts: set, kind: str):
    values = sorted(v for k, v in facts if k == kind)
    return values[0] if values else None


def compose_draft(evidence: EvidenceSet) -> list[Claim]:
    """Compose claims from the evidence set. Emits only grounded claims."""
    claims: list[Claim] = []
    n = 0

    def add(text: str, citations: list[str]) -> None:
        nonlocal n
        n += 1
        claims.append(Claim(claim_id=f"c{n}", text=text, citation_ids=citations))

    for rec in evidence.records.values():
        if rec.record_type != "temperature_log":
            continue
        facts = extract_facts(rec.text)
        equip = _first(facts, "equipment")
        batch = _first(facts, "batch")
        peak = _PEAK_RE.search(rec.text)
        limit = _LIMIT_RE.search(rec.text)
        abort = _ABORT_RE.search(rec.text)
        duration = _DURATION_RE.search(rec.text)
        if peak and equip and batch:
            add(
                f"Equipment {equip} processing batch {batch} peaked at "
                f"{float(peak.group(1)):.1f} °C.",
                [rec.record_id],
            )
        if limit:
            add(
                f"The required sterilization limit was {float(limit.group(1)):.1f} °C.",
                [rec.record_id],
            )
        if abort and duration:
            add(
                f"The cycle was aborted at {abort.group(1)}:{abort.group(2)} "
                f"after {duration.group(1)} minutes below the limit.",
                [rec.record_id],
            )

    for rec in evidence.records.values():
        if rec.record_type != "batch_record":
            continue
        facts = extract_facts(rec.text)
        batch = _first(facts, "batch")
        if batch and _DISPOSITION_RE.search(rec.text):
            add(f"Batch {batch} was quarantined and placed on hold.", [rec.record_id])
        qa_time = _first(facts, "time")
        if qa_time and _QA_RE.search(rec.text):
            add(f"QA was notified at {qa_time}.", [rec.record_id])

    return claims
