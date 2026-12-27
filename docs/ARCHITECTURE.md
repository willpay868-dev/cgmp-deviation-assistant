# Architecture — cGMP Deviation Investigation Assistant

**Status: LOCAL ONLY.** Synthetic data only. Not production, not
validated, never used at a real plant, never connected to any QMS.
This document describes what exists on disk as of Dec 26, 2026.

## What the system is

A retrieval + drafting + **deterministic verification gate** system
for one narrow job: drafting cGMP deviation investigations for
**temperature / sterilization excursions only**, from **two evidence
types only** — batch records and temperature/sensor logs.

The drafting is not the invention. The gate is. General AI tools
write fluently whether or not the evidence supports what they wrote;
in a deviation record, an unsupported root cause is a data-integrity
problem. So no draft leaves this system until deterministic code has
checked every claim in it against the evidence — and a named human
has signed off.

## Component map

```
 deviation description
        │
        ▼
 ┌─────────────┐   token-overlap ranking (pipeline)          ┌──────────────────┐
 │  RETRIEVAL  │ ──────────────────────────────────────────▶ │  EVIDENCE SET    │
 │             │   pgvector path: app/retrieval.py           │  batch records + │
 │             │   (bge-small embeddings, cosine <=>)        │  temperature logs│
 └─────────────┘                                             └────────┬─────────┘
                                                                    │
        ┌───────────────────────────────────────────────────────────┘
        ▼
 ┌─────────────┐   deterministic composer: app/drafter.py
 │    DRAFT    │   (live Gemini path app/generation.py exists
 │  (claims)   │    separately; any draft enters as claims)
 └──────┬──────┘
        ▼
 ┌──────────────────────────────────────────────────────────────┐
 │                         THE GATE                             │
 │  app/gate.py + app/facts.py — deterministic code only        │
 │                                                              │
 │  (a) citation existence — every cited record is real         │
 │  (b) citation support — every asserted fact (temperature,    │
 │      time, duration, equipment, batch) appears in the        │
 │      cited record; fact-free claims are unverifiable         │
 │  (c) evidence sufficiency — equipment, batch, peak temp,     │
 │      excursion window, required limit, disposition,          │
 │      QA notification all present                             │
 └──────┬───────────────────────────────┬───────────────────────┘
        │ all checks pass               │ any check fails
        ▼                               ▼
 ┌─────────────┐                 ┌──────────────────────────────┐
 │  AWAITING   │                 │  BLOCKED — specific missing- │
 │  HUMAN      │                 │  evidence list written to a  │
 │  SIGN-OFF   │                 │  local report; draft goes    │
 └──────┬──────┘                 │  NOWHERE                       │
        │ named human approves   └──────────────────────────────┘
        ▼
 ┌─────────────┐
 │  RELEASED   │  local artifact under runs/, labeled
 │  (local     │  "NOT A QMS RECORD"
 │   draft)    │
 └─────────────┘

 There is NO arrow to any QMS. The system has no QMS interface.
```

## Modules

| File | Role |
|---|---|
| `app/facts.py` | Deterministic typed-fact extraction (regex): temperatures, clock times, durations, equipment ids, batch ids. Same extractor runs on claims and evidence. |
| `app/gate.py` | The gate: evidence/claim models, checks (a)–(c), `run_gate`, and the explicit human `sign_off` step. No LLM, no I/O, no QMS interface. |
| `app/drafter.py` | Deterministic draft composer (fixed templates over extracted facts). Stands in for generation so the pipeline runs offline and reproducibly. |
| `app/pipeline.py` | End-to-end flow: retrieval → draft → gate → sign-off/release, with local run artifacts under `runs/`. |
| `app/retrieval.py` | pgvector top-k retrieval (cosine `<=>`) over the synthetic corpus; backend-selected embeddings. Pre-existing, unchanged. |
| `app/embeddings.py` | fastembed BAAI/bge-small-en-v1.5 (local, 384-dim) + deterministic TF-IDF baseline backend. Pre-existing, unchanged. |
| `app/ingest.py` | Loads the synthetic corpus into the local PostgreSQL/pgvector store. Pre-existing, unchanged. |
| `app/generation.py` + `app/gemini_transport.py` | Live Gemini generation via the Secure Vault connector helper; fail-closed. Pre-existing, unchanged. NOT wired into the gate pipeline — drafts from any source enter the gate as structured claims. |
| `app/main.py` | FastAPI stub (`/health`, `/investigate` shape, `/generate`). Pre-existing, unchanged. |

## The gate's checks, precisely

**(a) Citation existence.** Every claim must cite ≥1 record id, and
every cited id must exist in the evidence set. A citation to a
nonexistent record blocks the draft and names the id.

**(b) Citation support.** Facts are extracted from the claim text
itself (never trusted from claim metadata) and from each cited
record; every asserted fact must be present in the union of its cited
records. A fact asserted from the wrong record fails. A claim
asserting no verifiable fact (pure narrative, e.g. an invented root
cause) is **unverifiable** and fails — the gate only releases claims
whose factual content it can check.

**(c) Evidence sufficiency.** Seven required elements, each a
deterministic predicate over the evidence set: `equipment_id`,
`batch_id`, `peak_temperature` (a temperature in a temperature log),
`excursion_window` (≥2 log times or a duration), `required_limit`
(limit/setpoint wording + a temperature in a log), `disposition_action`
(quarantine/segregate/hold/reject wording), `qa_notification`
(notified/informed/alerted + QA wording). Missing elements are named
in the block report.

**Sign-off.** A passing draft is `awaiting_signoff`, not released.
`sign_off(result, approver, decision)` requires a non-empty human
name and an approve/reject decision. A blocked draft raises if
sign-off is attempted — the block is final until evidence or draft
changes and the gate is re-run.

## Evaluation surfaces

| Eval | What it measures | Where |
|---|---|---|
| Retrieval hit-rate | pgvector top-k membership, v1 (20 cases) + v2 (36 cases, 44 docs w/ distractors), bge-small vs TF-IDF | `eval/run_retrieval_eval.py`, `eval/METRICS.md` |
| Gate eval | Gated vs ungated: unsupported-claim rate on released drafts, abstention recall (evidence removed), release rate (complete evidence), missing-element exact match — 12 synthetic cases, ground truth by construction | `eval/run_gate_eval.py`, `eval/gate_eval_results.md` |
| RAGAS | Generation-quality scores (faithfulness, answer_relevancy, context_precision), partial — blocked repeatedly by the Gemini free-tier daily quota | `eval/run_ragas.py`, `eval/ragas_results.md` |

## Quality gates

- `tests/` — pytest, 22 tests, no mocks of the code under test.
- ruff — clean on all Dec 26 code; pre-existing findings in older
  files are recorded in the upgrade report, not silently fixed.
- bandit — clean on all Dec 26 code; 6 pre-existing Low findings in
  `app/gemini_transport.py` / `app/ingest.py`, recorded in the report.
- `.github/workflows/ci.yml` — the same checks as a GitHub Actions
  workflow, authored and staged locally only; this repo has never
  been pushed.

## Hard limits (by design, not by omission)

- Scope: temperature/sterilization excursions only; batch records +
  temperature logs only. Other deviation types are out of scope.
- Fact extraction is regex-based over five fact types; prose that
  expresses a value in words ("one hundred eighteen degrees") is not
  extracted and a claim using it would be unverifiable → blocked.
- The corpus is small and synthetic; every number in this repo is a
  local development measurement on hand-authored data.
