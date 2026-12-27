# Live Generation Test — Result

**SYNTHETIC data only** — invented scenario, no real SOP or company data.
Run Dec 22, 2026, approved by Will the same day. Script:
`eval/run_live_test.py` (raw record: `eval/live_test_raw.json`).

## Setup

- **Access proof first:** connector helper `list-models` → status ok,
  **50 models**, `gemini-3.5-flash` confirmed listed.
- **Transport:** `app/gemini_transport.py` → subprocess call to the
  `custom.google-gemini` connector helper. Will's key is held by the
  Secure Vault connector; **no key exists in this project** (no file,
  env var, or log).
- **Case:** `syn-001` (v1) — room temperature monitor above the
  fictional SOP limit for 20 minutes; first investigation steps?
- **Retrieval:** pgvector, local fastembed BAAI/bge-small-en-v1.5
  semantic backend, v1 store, top-3 → `doc-001, doc-018, doc-009`.
  Expected reference `doc-001` was retrieved at rank 1.
- **Prompt:** answer only from the retrieved context, cite doc ids.

## Result

- **Model:** gemini-3.5-flash (via vault connector helper)
- **Status:** ok — **latency 21.43s**, no 503, no retry needed.
- **Answer returned:**

> Based on the provided context, the first steps to take when a monitored room exceeds its SOP temperature limit are:
> 1. Segregate the material exposed during the excursion window.
> 2. Record the time, observer, and location contemporaneously.
> 3. Notify QA.
> 4. Open a deviation.
> 5. Verify the monitor calibration with an independent reading before assessing product impact.
>
> [doc-001]

## Manual grounding check (human read, Dec 22, 2026)

- **Citation:** PASS — the answer cites [doc-001], the expected and
  top-ranked retrieved doc.
- **Stayed within context:** PASS — every step in the answer comes
  from doc-001's text. Nothing was imported from the other two
  retrieved docs (doc-018, doc-009) and no outside facts were added.
- **Coverage:** all 4 expected answer points for syn-001 are present
  (segregate material from the excursion window; contemporaneous
  ALCOA+ record; notify QA + open a deviation; check calibration
  with an independent reading).

## Honest label

One synthetic case, answered correctly and grounded. This proves the
live vault-helper → Gemini → grounded-answer path works end to end;
it is NOT a quality metric. Scored evaluation is in
`eval/ragas_results.md`.
