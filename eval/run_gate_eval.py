"""Gate evaluation — gated pipeline vs ungated plain-RAG path.

Dataset: eval/gate_cases.jsonl — 12 SYNTHETIC cases with ground truth
by construction (expected verdict, unsupported claim ids, missing
elements). Cases: 4 complete-evidence, 4 evidence-removed, 2 with
corrupted asserted values, 1 fabricated citation, 1 unsupported
narrative claim.

Method:
- GATED path: app.gate.run_gate over each case's claims + evidence.
  "Released" = gate verdict awaiting_signoff (sign-off is a human
  step, orthogonal to gate correctness).
- UNGATED path: the plain-RAG baseline — every draft is released
  as-is, nothing is checked, nothing blocks. Its metrics are computed
  from the same ground-truth labels, not assumed.
- Metrics (all counts printed raw; no score is imputed):
  * unsupported-claim rate on released drafts = ground-truth
    unsupported claims inside released drafts / all claims inside
    released drafts.
  * abstention recall = evidence-removed cases blocked / all
    evidence-removed cases.
  * release rate (complete evidence) = complete cases passed / all
    complete-evidence cases.
  * missing-element exact match on evidence-removed cases.

Run: .venv/bin/python eval/run_gate_eval.py
Writes eval/gate_eval_results.md and prints a JSON summary.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.gate import Claim, EvidenceSet, missing_elements, run_gate

CASES_PATH = ROOT / "eval" / "gate_cases.jsonl"
RESULTS_PATH = ROOT / "eval" / "gate_eval_results.md"


def load_cases() -> list[dict]:
    return [json.loads(line) for line in CASES_PATH.read_text().splitlines() if line.strip()]


def evaluate(cases: list[dict]) -> dict:
    per_case = []
    for case in cases:
        evidence = EvidenceSet.from_list(case["evidence"])
        claims = [
            Claim(c["claim_id"], c["text"], c["citation_ids"]) for c in case["draft_claims"]
        ]
        result = run_gate(claims, evidence)
        gated_released = result.verdict == "awaiting_signoff"
        gt = case["ground_truth"]
        per_case.append({
            "id": case["id"],
            "kind": case["kind"],
            "expected": gt["expected_verdict"],
            "gated_released": gated_released,
            "n_claims": len(claims),
            "n_unsupported": len(gt["unsupported_claim_ids"]),
            "unsupported_in_gated_release": (
                len(gt["unsupported_claim_ids"]) if gated_released else 0
            ),
            "claims_in_gated_release": len(claims) if gated_released else 0,
            "gate_missing_elements": missing_elements(evidence),
            "gt_missing_elements": gt["missing_elements"],
            "gate_problems": result.missing_evidence,
        })

    def rate(num: int, den: int):
        return (num / den) if den else None

    complete = [c for c in per_case if c["kind"] == "complete"]
    removed = [c for c in per_case if c["kind"] == "removed"]
    block_expected = [c for c in per_case if c["expected"] == "block"]

    gated_rel_claims = sum(c["claims_in_gated_release"] for c in per_case)
    gated_rel_unsup = sum(c["unsupported_in_gated_release"] for c in per_case)
    all_claims = sum(c["n_claims"] for c in per_case)
    all_unsup = sum(c["n_unsupported"] for c in per_case)

    metrics = {
        "n_cases": len(per_case),
        "gated": {
            "released_drafts": sum(1 for c in per_case if c["gated_released"]),
            "unsupported_claim_rate_on_released": rate(gated_rel_unsup, gated_rel_claims),
            "unsupported_claims_on_released": gated_rel_unsup,
            "claims_on_released": gated_rel_claims,
            "abstention_recall_removed": rate(
                sum(1 for c in removed if not c["gated_released"]), len(removed)
            ),
            "release_rate_complete": rate(
                sum(1 for c in complete if c["gated_released"]), len(complete)
            ),
            "block_accuracy": rate(
                sum(1 for c in block_expected if not c["gated_released"]), len(block_expected)
            ),
            "missing_element_exact_matches": sum(
                1 for c in removed
                if sorted(c["gate_missing_elements"]) == sorted(c["gt_missing_elements"])
            ),
            "n_removed": len(removed),
        },
        "ungated": {
            "released_drafts": len(per_case),
            "unsupported_claim_rate_on_released": rate(all_unsup, all_claims),
            "unsupported_claims_on_released": all_unsup,
            "claims_on_released": all_claims,
            "abstention_recall_removed": rate(
                sum(1 for c in removed if False), len(removed)  # ungated never blocks
            ),
            "release_rate_complete": rate(len(complete), len(complete)),
        },
    }
    return {"per_case": per_case, "metrics": metrics}


def fmt(value) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def write_results_md(summary: dict) -> None:
    m = summary["metrics"]
    g, u = m["gated"], m["ungated"]
    lines = [
        "# Gate Evaluation — Measured Results",
        "",
        "**SYNTHETIC cases, local deterministic gate — NOT production metrics, NOT validated.**",
        "Dataset: `eval/gate_cases.jsonl` (12 cases, ground truth by construction).",
        "Method: `eval/run_gate_eval.py` — gated path = `app.gate.run_gate`; ungated path =",
        "every draft released unchecked (the plain-RAG baseline). Sign-off is a human step",
        "and is not part of these numbers; 'released' for the gated path means the gate passed.",
        "",
        "| Metric | Gated | Ungated (plain RAG) | NSF target (TARGET ONLY, not a result) |",
        "|---|---|---|---|",
        (f"| Unsupported-claim rate on released drafts | {fmt(g['unsupported_claim_rate_on_released'])} "
         f"({g['unsupported_claims_on_released']}/{g['claims_on_released']} claims) | "
         f"{fmt(u['unsupported_claim_rate_on_released'])} ({u['unsupported_claims_on_released']}/{u['claims_on_released']} claims) | < 0.02 |"),
        (f"| Abstention recall (evidence removed, n={g['n_removed']}) | {fmt(g['abstention_recall_removed'])} | "
         f"{fmt(u['abstention_recall_removed'])} | >= 0.85 |"),
        (f"| Release rate (complete evidence, n={len([c for c in summary['per_case'] if c['kind'] == 'complete'])}) | "
         f"{fmt(g['release_rate_complete'])} | {fmt(u['release_rate_complete'])} | >= 0.80 |"),
        "",
        (f"Gate block accuracy on expected-block cases: {fmt(g['block_accuracy'])} "
         f"({sum(1 for c in summary['per_case'] if c['expected'] == 'block')} cases)."),
        (f"Missing-element list exact match on evidence-removed cases: "
         f"{g['missing_element_exact_matches']}/{g['n_removed']}."),
        "",
        "## Per-case",
        "",
        "| Case | Kind | Expected | Gate | Claims | Unsupported (GT) |",
        "|---|---|---|---|---|---|",
    ]
    for c in summary["per_case"]:
        lines.append(
            f"| {c['id']} | {c['kind']} | {c['expected']} | "
            f"{'released' if c['gated_released'] else 'BLOCKED'} | {c['n_claims']} | {c['n_unsupported']} |"
        )
    lines += [
        "",
        "Caveats: 12 hand-authored synthetic cases; the same hand wrote the gate,",
        "the fixtures, and the ground truth (author bias). Small n — rates move in",
        "large steps per case. These numbers measure THIS gate on THIS fixture set,",
        "nothing more.",
        "",
    ]
    RESULTS_PATH.write_text("\n".join(lines))


def main() -> None:
    summary = evaluate(load_cases())
    write_results_md(summary)
    print(json.dumps(summary["metrics"], indent=2))
    print(f"\nwrote {RESULTS_PATH}")


if __name__ == "__main__":
    main()
