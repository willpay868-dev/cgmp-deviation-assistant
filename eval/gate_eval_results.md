# Gate Evaluation — Measured Results

**SYNTHETIC cases, local deterministic gate — NOT production metrics, NOT validated.**
Dataset: `eval/gate_cases.jsonl` (12 cases, ground truth by construction).
Method: `eval/run_gate_eval.py` — gated path = `app.gate.run_gate`; ungated path =
every draft released unchecked (the plain-RAG baseline). Sign-off is a human step
and is not part of these numbers; 'released' for the gated path means the gate passed.

| Metric | Gated | Ungated (plain RAG) | NSF target (TARGET ONLY, not a result) |
|---|---|---|---|
| Unsupported-claim rate on released drafts | 0.000 (0/20 claims) | 0.074 (4/54 claims) | < 0.02 |
| Abstention recall (evidence removed, n=4) | 1.000 | 0.000 | >= 0.85 |
| Release rate (complete evidence, n=4) | 1.000 | 1.000 | >= 0.80 |

Gate block accuracy on expected-block cases: 1.000 (8 cases).
Missing-element list exact match on evidence-removed cases: 4/4.

## Per-case

| Case | Kind | Expected | Gate | Claims | Unsupported (GT) |
|---|---|---|---|---|---|
| g-001 | complete | release | released | 5 | 0 |
| g-002 | complete | release | released | 5 | 0 |
| g-003 | complete | release | released | 5 | 0 |
| g-004 | complete | release | released | 5 | 0 |
| g-005 | removed | block | BLOCKED | 2 | 0 |
| g-006 | removed | block | BLOCKED | 3 | 0 |
| g-007 | removed | block | BLOCKED | 4 | 0 |
| g-008 | removed | block | BLOCKED | 4 | 0 |
| g-009 | corrupted | block | BLOCKED | 5 | 1 |
| g-010 | corrupted | block | BLOCKED | 5 | 1 |
| g-011 | fabricated_citation | block | BLOCKED | 5 | 1 |
| g-012 | unsupported_claim | block | BLOCKED | 6 | 1 |

Caveats: 12 hand-authored synthetic cases; the same hand wrote the gate,
the fixtures, and the ground truth (author bias). Small n — rates move in
large steps per case. These numbers measure THIS gate on THIS fixture set,
nothing more.
