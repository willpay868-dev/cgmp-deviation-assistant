"""The deterministic verification gate — the centerpiece of this system.

Scope (narrow, by design): deviation investigations for temperature /
sterilization excursions ONLY, over two evidence types ONLY — batch
records and temperature/sensor logs.

A draft is a list of structured claims. Each claim carries the ids of
the evidence records it cites. The gate checks, with deterministic
code only (no LLM anywhere in this module):

(a) Citation existence — every cited record id is a real record in
    the evidence set, and every claim cites at least one record.
(b) Citation support — every typed fact asserted in the claim text
    (temperature, time, duration, equipment id, batch id — extracted
    by app/facts.py) is present in the cited records. A claim that
    asserts NO verifiable fact is unverifiable and fails: the gate
    only releases claims whose factual content it can check.
(c) Evidence sufficiency — the evidence set as a whole contains every
    required element of a temperature/sterilization-excursion
    investigation (see REQUIRED_ELEMENTS). Missing elements are named.

If any check fails, the gate BLOCKS the draft: it returns a specific
missing-evidence / failure list and writes nothing. If all checks
pass, the draft becomes AWAITING_SIGNOFF — it is not released until a
named human signs off via sign_off(). The gate has no QMS interface
of any kind and never writes to one; a "release" in this system is a
local draft artifact, explicitly not a QMS record.
"""
import re
from dataclasses import dataclass, field

from app.facts import extract_facts, format_fact

# --- Evidence model -------------------------------------------------------


@dataclass
class EvidenceRecord:
    record_id: str
    record_type: str  # "batch_record" | "temperature_log"
    text: str
    label: str = "SYNTHETIC"


@dataclass
class EvidenceSet:
    records: dict[str, EvidenceRecord] = field(default_factory=dict)

    @classmethod
    def from_list(cls, items: list[dict]) -> "EvidenceSet":
        return cls(records={
            item["record_id"]: EvidenceRecord(
                record_id=item["record_id"],
                record_type=item["record_type"],
                text=item["text"],
                label=item.get("label", "SYNTHETIC"),
            )
            for item in items
        })

    def facts(self) -> set:
        out: set = set()
        for rec in self.records.values():
            out |= extract_facts(rec.text)
        return out

    def facts_of_type(self, record_type: str) -> set:
        out: set = set()
        for rec in self.records.values():
            if rec.record_type == record_type:
                out |= extract_facts(rec.text)
        return out

    def text_of_type(self, record_type: str) -> str:
        return "\n".join(
            rec.text for rec in self.records.values() if rec.record_type == record_type
        )

    def all_text(self) -> str:
        return "\n".join(rec.text for rec in self.records.values())


# --- Claim model ----------------------------------------------------------


@dataclass
class Claim:
    claim_id: str
    text: str
    citation_ids: list[str]


# --- Evidence sufficiency: required elements ------------------------------
#
# Each detector is a deterministic predicate over the evidence set.
# The element names below are the names reported in missing-evidence
# lists when the gate blocks.

_LIMIT_WORD_RE = re.compile(r"\b(limit|required|setpoint|specification)\b", re.IGNORECASE)
_DISPOSITION_RE = re.compile(r"\b(quarantin\w*|segregat\w*|on hold|rejected)\b", re.IGNORECASE)
_QA_NOTIFY_RE = re.compile(
    r"(notified|informed|alerted)\s+(QA|quality assurance)\b"
    r"|(QA|quality assurance)\s+(was\s+)?(notified|informed|alerted)\b",
    re.IGNORECASE,
)


def _has_equipment(ev: EvidenceSet) -> bool:
    return any(kind == "equipment" for kind, _ in ev.facts())


def _has_batch(ev: EvidenceSet) -> bool:
    return any(kind == "batch" for kind, _ in ev.facts())


def _has_peak_temperature(ev: EvidenceSet) -> bool:
    return any(kind == "temp_c" for kind, _ in ev.facts_of_type("temperature_log"))


def _has_excursion_window(ev: EvidenceSet) -> bool:
    log_facts = ev.facts_of_type("temperature_log")
    times = [v for kind, v in log_facts if kind == "time"]
    durations = [v for kind, v in log_facts if kind == "duration_min"]
    return len(times) >= 2 or len(durations) >= 1


def _has_required_limit(ev: EvidenceSet) -> bool:
    for rec in ev.records.values():
        if rec.record_type != "temperature_log":
            continue
        if _LIMIT_WORD_RE.search(rec.text) and any(
            kind == "temp_c" for kind, _ in extract_facts(rec.text)
        ):
            return True
    return False


def _has_disposition(ev: EvidenceSet) -> bool:
    return bool(_DISPOSITION_RE.search(ev.all_text()))


def _has_qa_notification(ev: EvidenceSet) -> bool:
    return bool(_QA_NOTIFY_RE.search(ev.all_text()))


REQUIRED_ELEMENTS: dict[str, object] = {
    "equipment_id": _has_equipment,
    "batch_id": _has_batch,
    "peak_temperature": _has_peak_temperature,
    "excursion_window": _has_excursion_window,
    "required_limit": _has_required_limit,
    "disposition_action": _has_disposition,
    "qa_notification": _has_qa_notification,
}


def missing_elements(evidence: EvidenceSet) -> list[str]:
    """Required investigation elements absent from the evidence set."""
    return [name for name, check in REQUIRED_ELEMENTS.items() if not check(evidence)]


# --- Gate -----------------------------------------------------------------


@dataclass
class ClaimResult:
    claim_id: str
    ok: bool
    failures: list[str] = field(default_factory=list)


@dataclass
class GateResult:
    verdict: str  # "blocked" | "awaiting_signoff" | "released" | "rejected"
    claim_results: list[ClaimResult]
    missing_evidence: list[str]
    signed_off_by: str | None = None

    @property
    def blocked(self) -> bool:
        return self.verdict == "blocked"


def check_claim(claim: Claim, evidence: EvidenceSet) -> ClaimResult:
    """Checks (a) citation existence and (b) citation support for one claim."""
    failures: list[str] = []

    # (a) citation existence
    if not claim.citation_ids:
        failures.append(f"claim {claim.claim_id} cites no evidence record")
        return ClaimResult(claim.claim_id, False, failures)
    cited_facts: set = set()
    for cid in claim.citation_ids:
        rec = evidence.records.get(cid)
        if rec is None:
            failures.append(
                f"claim {claim.claim_id} cites record {cid}, "
                "which is not in the evidence set"
            )
        else:
            cited_facts |= extract_facts(rec.text)
    if failures:
        return ClaimResult(claim.claim_id, False, failures)

    # (b) citation support — every fact the claim asserts must appear
    # in the records it cites; a claim with no verifiable fact fails.
    asserted = extract_facts(claim.text)
    if not asserted:
        failures.append(
            f"claim {claim.claim_id} asserts no verifiable fact "
            "(no temperature, time, duration, equipment, or batch) — unverifiable"
        )
        return ClaimResult(claim.claim_id, False, failures)
    for fact in sorted(asserted, key=str):
        if fact not in cited_facts:
            failures.append(
                f"claim {claim.claim_id} asserts {format_fact(fact)}, "
                f"not found in cited record(s) {', '.join(claim.citation_ids)}"
            )
    return ClaimResult(claim.claim_id, not failures, failures)


def run_gate(claims: list[Claim], evidence: EvidenceSet) -> GateResult:
    """Run all three checks. Any failure blocks the draft; nothing is written."""
    claim_results = [check_claim(c, evidence) for c in claims]
    missing = missing_elements(evidence)

    problems: list[str] = []
    for res in claim_results:
        problems.extend(res.failures)
    problems.extend(
        f"missing required evidence element: {name}" for name in missing
    )

    if problems:
        return GateResult(
            verdict="blocked",
            claim_results=claim_results,
            missing_evidence=problems,
        )
    return GateResult(
        verdict="awaiting_signoff",
        claim_results=claim_results,
        missing_evidence=[],
    )


def sign_off(result: GateResult, approver: str, decision: str) -> GateResult:
    """Human sign-off step, modeled explicitly.

    Only a draft whose verdict is "awaiting_signoff" can be released,
    and only by a named human approving. A blocked draft can never be
    signed off into release — the gate's block is final until the
    evidence or the draft changes and the gate is re-run.
    """
    if result.verdict == "blocked":
        raise ValueError("a blocked draft cannot be signed off; fix the evidence or draft and re-run the gate")
    if result.verdict != "awaiting_signoff":
        raise ValueError(f"draft already decided (verdict={result.verdict})")
    if not approver or not approver.strip():
        raise ValueError("sign-off requires a named human approver")
    if decision not in ("approve", "reject"):
        raise ValueError("decision must be 'approve' or 'reject'")
    result.signed_off_by = approver
    result.verdict = "released" if decision == "approve" else "rejected"
    return result
