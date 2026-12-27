# RAGAS Scoring — Results

**SYNTHETIC corpus, local retrieval — NOT production metrics.**
Run Dec 22, 2026, approved by Will the same day. Script:
`eval/run_ragas.py` (raw record: `eval/ragas_raw.json`,
generated answers: `eval/ragas_answers.json`).

## Configuration (as run)

- **Generation + judge model:** gemini-3.5-flash, via the
  `custom.google-gemini` vault connector helper
  (`app/gemini_transport.py`) — generation directly, judging via a
  LangChain `LLM` wrapper that shells out to the same helper.
  No key exists in this project.
- **RAGAS embeddings:** local fastembed BAAI/bge-small-en-v1.5
  (the project's retrieval model), via a LangChain embeddings wrapper.
- **Library:** ragas 0.4.4. **Metrics attempted:** `faithfulness`,
  `answer_relevancy`, `context_precision` (ragas.metrics singletons).
- **Retrieval:** pgvector, bge-small semantic backend, v1 store, top-3.
- **Scoring integrity:** harness inspected — generation failures are
  excluded with reasons; RAGAS ran with `raise_exceptions=False` so
  failed judge calls yield NaN, which are counted as failed/excluded.
  No score was defaulted, imputed, or forced anywhere.

## Outcome — generation partial, judging blocked by the daily free-tier quota

### Generation: 17 of 20 cases answered

| Case | Result |
|---|---|
| syn-001…syn-013, syn-015, syn-016, syn-017, syn-019 (17 cases) | ok — answers saved in `eval/ragas_answers.json` |
| syn-014 | **EXCLUDED** — HTTP 429 (quota) during generation |
| syn-018 | **EXCLUDED** — HTTP 503 (high demand), still failing after the connector doc's wait-25s-and-retry-once |
| syn-020 | **EXCLUDED** — HTTP 429 (quota) during generation |

### Judging: 0 of 17 cases scored — NO RAGAS SCORES WERE MEASURED

All judge calls failed with **HTTP 429**: the Gemini free-tier
**daily** generate-content quota was exhausted (the API's own error:
"Generate content requests per day limit exceeded on Free Tier …
limit: 20 … Please retry in ~12h57m"). The day's call volume — the
Step-1 live test, 20 generation attempts, plus any other same-key
use — consumed the daily allowance before judging started.

| Metric (ragas 0.4.4) | n scored | n failed (NaN) | Score |
|---|---|---|---|
| faithfulness | 0 / 17 | 17 | **not measured** |
| answer_relevancy | 0 / 17 | 17 | **not measured** |
| context_precision | 0 / 17 | 17 | **not measured** |

Per the rate-limit hard stop, no further Gemini calls were made
after the 429s — no retry loop, no model swap, no workaround.

## How to finish this (after the daily quota resets, ~13h from the run)

The 17 generated answers are saved, so scoring alone can be re-run
without spending generation calls:

```bash
.venv/bin/python eval/run_ragas.py --skip-generate --limit 17
```

Budget note for the rerun: judging needs roughly 4 judge calls per
case (≈68 calls for 17 cases), which itself exceeds a 20/day
free-tier allowance — so either score a smaller documented subset
(`--limit 10` ⇒ the first 10 saved records, ≈40 judge calls, still
above 20/day) or spread scoring across days / use a paid-tier key.
Any future scores must be labeled with the actual n scored, exactly
as this file labels the current n = 0.

## Dec 23, 2026 subset rerun — STILL BLOCKED by HTTP 429 (quota not yet reset)

Approved by Will Dec 23, 2026: score a subset of 5 saved answers
only, no regeneration. Run at ~01:40–01:43 ET Dec 23 with:

```bash
.venv/bin/python eval/run_ragas.py --skip-generate --limit 5
```

- **Subset:** RAGAS subset n=5 of 17 saved answers (20-case synthetic
  set) — syn-001 through syn-005, all generation-ok. Label for any
  future quoting: RAGAS subset n=5 of 17 saved answers (20-case
  synthetic set), gemini-3.5-flash judge via vault connector, local
  bge-small embeddings, synthetic corpus only — NOT production
  metrics.
- **Pre-checks passed:** PostgreSQL 16 + pgvector cluster was down
  after restart; started it (online, accepting connections).
  Gemini access proven with the harmless read
  (`gemini_api.py list-models`: 50 models, gemini-3.5-flash present).
- **Outcome: 0 of 5 cases scored — RAGAS STILL NOT MEASURED.**
  All 15 judge jobs (3 metrics × 5 cases) failed with HTTP 429.
  The dominant error was the same daily free-tier quota as Dec 22:
  "Generate content requests per day limit exceeded on Free Tier …
  limit: 20 … Please retry in ~1h17m–1h18m" (from ~01:42 ET, i.e.
  reset expected ~03:00 ET Dec 23 — this 01:40 ET run came BEFORE
  that reset). Some calls instead hit the per-minute limit
  (limit: 5, retry in ~18–46s). The API's quota message names
  model gemini-3.6-flash, as it did on Dec 22, although the script
  requests gemini-3.5-flash.
- Per-case results (all failed/excluded, reason HTTP 429, no score
  imputed or defaulted): syn-001, syn-002, syn-003, syn-004,
  syn-005 — faithfulness, answer_relevancy, and context_precision
  all NaN → null in `eval/ragas_raw.json` (which now records this
  subset run: n_attempted=5, n_generation_ok=5, n_scored=0,
  n_failed_nan=5 for every metric).

| Metric (ragas 0.4.4) | n scored | n failed (NaN) | Score |
|---|---|---|---|
| faithfulness | 0 / 5 | 5 | **not measured** |
| answer_relevancy | 0 / 5 | 5 | **not measured** |
| context_precision | 0 / 5 | 5 | **not measured** |

- Per the rate-limit hard stop: no retry, no rerun, no model swap,
  and no further Gemini calls were made after these 429s.
- Local checks after the run: `make test` and `make eval` still
  pass; the 20 saved generation records in
  `eval/ragas_answers.json` are intact.
- **Next realistic window:** rerun the same subset command after
  ~03:00 ET Dec 23 (when the API's retry timer expires), keeping in
  mind judging for 5 cases still needs ~15–20 generate-content
  calls against a 20/day free-tier allowance, and the 5/minute
  limit may also NaN some jobs when calls run in parallel
  (max_workers=4 in the script). A paid-tier key remains the
  durable fix. Any future scores must carry the actual n scored.

## Dec 23, 2026 after-reset subset run (scheduled ~04:26 ET) — PARTIAL: 1 of 15 metric-cases scored

Approved by Will Dec 23, 2026; run at the scheduled time, after the
quota-reset time (~03:00 ET) indicated by the earlier API retry
timer. Same command, no regeneration:

```bash
.venv/bin/python eval/run_ragas.py --skip-generate --limit 5
```

- **Label (use exactly):** RAGAS subset n=5 of 17 saved answers
  (20-case synthetic set), gemini-3.5-flash judge via vault
  connector, local bge-small embeddings, synthetic corpus only —
  NOT production metrics.
- **Quota guard verified present before any Gemini call:**
  judge calls serialized and paced one start per 13s
  (`JUDGE_MIN_INTERVAL_S = 13.0`, `_pace_judge_call()`),
  `RunConfig(max_workers=1, max_retries=1)` (single attempt, no
  retries). Harness inspected again: failed judge calls yield NaN,
  counted as failed/excluded; no score defaulted, imputed, or forced.
- **Pre-checks passed:** PostgreSQL 16 + pgvector cluster was down
  after a restart; started it (online, accepting connections).
  Gemini access proven with the harmless read
  (`gemini_api.py list-models`: 50 models, gemini-3.5-flash present).
- **judge_call_count: 19** (as recorded in `eval/ragas_raw.json`).
- **Outcome — PARTIAL, mostly failed:**

| Metric (ragas 0.4.4) | n scored | n failed (NaN) | Mean over scored |
|---|---|---|---|
| faithfulness | 0 / 5 | 5 | **not measured** |
| answer_relevancy | 0 / 5 | 5 | **not measured** |
| context_precision | 1 / 5 | 4 | **1.0 (n=1 only)** |

- Per-case: syn-001, syn-002, syn-003, syn-005 — all three metrics
  NaN → null (failed/excluded, no score imputed). syn-004 —
  context_precision 1.0; faithfulness and answer_relevancy NaN.
  The single context_precision score (syn-004, 1.0, n=1) is NOT a
  usable aggregate for the subset.
- **Failure reason NOT captured:** the run's console log was lost
  when the service/VM restarted mid-reporting (Postgres was found
  down again afterwards and was restarted for the local checks).
  `eval/ragas_raw.json` was written by the completed run (it records
  judge_call_count=19 and the table above) but the script does not
  persist per-call error notes, so whether the NaN failures were
  HTTP 429 or another helper failure **cannot be confirmed from the
  surviving evidence** — it is not asserted here. No rerun was made:
  a rerun would spend further calls against the same daily cap and,
  if the failures were 429s, would violate the rate-limit hard stop.
- Local checks after the run: `make test` and `make eval` pass;
  the 20 saved generation records in `eval/ragas_answers.json`
  (17 generation-ok) are intact; project tree scanned — no key-like
  strings written anywhere.
- **Bottom line:** RAGAS remains effectively **not measured** —
  faithfulness and answer_relevancy unmeasured, context_precision
  scored on 1 of 5 cases only. A paid-tier key remains the durable
  fix; any future run needs per-call error capture persisted to disk
  so a lost console log cannot lose the failure reason.

## Dec 24, 2026 subset run (scheduled 05:17 ET) — PARTIAL: first scores measured, then HTTP 429

Approved by Will Dec 23, 2026 ("Try once more tomorrow with a smaller
3-case subset"). Run at the scheduled time, no regeneration:

```bash
.venv/bin/python eval/run_ragas.py --skip-generate --limit 3
```

- **Label (use exactly):** RAGAS subset n=3 of 17 saved answers
  (20-case synthetic set), gemini-3.5-flash judge via vault
  connector, local bge-small embeddings, synthetic corpus only —
  NOT production metrics.
- **Full console log persisted:** `eval/ragas_run_2026-12-24.log`
  (tee'd, survived the run — unlike the Dec 23 after-reset run).
- **Quota guard verified present before any Gemini call:** judge
  calls serialized and paced one start per 13s
  (`JUDGE_MIN_INTERVAL_S = 13.0`, `_pace_judge_call()`),
  `RunConfig(max_workers=1, max_retries=1)` (single attempt, no
  retries). Harness inspected again: failed judge calls yield NaN,
  counted as failed/excluded; no score defaulted, imputed, or forced.
- **Pre-checks passed:** PostgreSQL 16 + pgvector cluster was down
  after a restart; started it (online, accepting connections).
  Gemini access proven with the harmless read
  (`gemini_api.py list-models`: 50 models, gemini-3.5-flash present).
- **judge_call_count: 20** (as recorded in `eval/ragas_raw.json`).
  Note: a 503 retry inside the transport is an extra physical call
  not counted in judge_call_count (see raw file's pacing note).
- **Outcome — PARTIAL, first RAGAS scores measured:**

| Metric (ragas 0.4.4) | n scored | n failed (NaN) | Mean over scored (partial-n only) |
|---|---|---|---|
| faithfulness | 2 / 3 | 1 | **1.0 (n=2 only)** |
| answer_relevancy | 2 / 3 | 1 | **0.9007 (n=2 only)** |
| context_precision | 1 / 3 | 2 | **1.0 (n=1 only)** |

  These means are over the scored cases ONLY, with the n stated —
  they are NOT full-subset (n=3) scores for any metric.

- Per-case (null = failed/excluded, no score imputed):

| Case | faithfulness | answer_relevancy | context_precision |
|---|---|---|---|
| syn-001 | null | null | 1.0 |
| syn-002 | 1.0 | 0.9145 | null |
| syn-003 | 1.0 | 0.8869 | null |

- **Failure evidence from the persisted log:** 4 of 9 judge jobs
  failed — Job[0]: helper transport failure, traceback truncated by
  the transport's 800-char stderr cap at the
  `urllib.request.open(..., timeout=60)` call after ~60s (exact
  terminal error not captured beyond that); Job[1]: HTTP 503 (high
  demand); Job[5] and Job[8]: **HTTP 429** — Gemini free-tier daily
  generate-content quota exceeded (limit: 20/day, API names model
  gemini-3.6-flash although the script requests gemini-3.5-flash;
  retry in ~21h34m / ~21h31m respectively).
- Per the rate-limit hard stop: no rerun, no retry loop, no model
  swap, and no further Gemini calls were made after this run.
- Local checks after the run: `make test` and `make eval` pass;
  the 20 saved generation records in `eval/ragas_answers.json`
  (17 generation-ok) are intact; project tree scanned — no
  key-like strings written anywhere.
- **Bottom line:** RAGAS is now **partially measured** on this
  subset — faithfulness 2/3, answer_relevancy 2/3,
  context_precision 1/3, all labeled as above. It is still not a
  full-subset or full-set measurement, and the daily free-tier cap
  (20/day) remains the blocker; a paid-tier key remains the
  durable fix.

## Dec 26, 2026 batch run (scheduled 05:15 ET) — PARTIAL: syn-004–006, then HTTP 429

Approved by Will Dec 25, 2026 (the `--cases` script fix and this
re-queue). Run at the scheduled time, no regeneration:

```bash
.venv/bin/python eval/run_ragas.py --skip-generate --cases syn-004,syn-005,syn-006
```

- **Label (use exactly):** RAGAS cumulative partial,
  gemini-3.5-flash judge via vault connector, local bge-small
  embeddings, synthetic corpus only — NOT production metrics.
- **Full console log persisted:** `eval/ragas_run_2026-12-26.log`
  (tee'd, complete, ends `EXIT:0`).
- **`--cases` fix verified before any Gemini call:** `--help` lists
  `--cases`; quota guard intact — judge calls serialized and paced
  one start per 13s (`JUDGE_MIN_INTERVAL_S = 13.0`),
  `RunConfig(max_workers=1, max_retries=1)` (single attempt, no
  retries). Harness inspected again: `raise_exceptions=False`,
  failed judge calls yield NaN → null, counted as failed/excluded;
  no score defaulted, imputed, or forced.
- **Pre-checks passed:** PostgreSQL 16.16 + pgvector 0.6.0 cluster
  was down; started it (online, accepting connections). Gemini
  access proven with the harmless read
  (`gemini_api.py list-models`: 50 models, gemini-3.5-flash present).
- **judge_call_count: 21** (as recorded in `eval/ragas_raw.json`,
  which now records this batch run).
- **Outcome — PARTIAL for this batch (3 cases, 9 metric-cases):**

| Metric (ragas 0.4.4) | n scored | n failed (NaN) | Mean over scored (batch only) |
|---|---|---|---|
| faithfulness | 2 / 3 | 1 | **0.8572 (n=2 only)** |
| answer_relevancy | 2 / 3 | 1 | **0.8721 (n=2 only)** |
| context_precision | 2 / 3 | 1 | **1.0 (n=2 only)** |

- Per-case this batch (null = failed/excluded, no score imputed):

| Case | faithfulness | answer_relevancy | context_precision |
|---|---|---|---|
| syn-004 | 0.7143 | 0.8962 | 1.0 |
| syn-005 | null | 0.8481 | 1.0 |
| syn-006 | 1.0 | null | null |

- **Failure evidence from the persisted log:** 3 of 9 judge jobs
  failed — Job[3]: helper transport failure, traceback truncated by
  the transport's 800-char stderr cap at the
  `urllib.request.open(..., timeout=60)` call (exact terminal error
  not captured beyond that); Job[7] and Job[8]: **HTTP 429** —
  Gemini free-tier daily generate-content quota exceeded (limit:
  20/day, API names model gemini-3.6-flash although the script
  requests gemini-3.5-flash; retry in ~21h33m / ~21h32m).
- Per the rate-limit hard stop: no rerun, no retry loop, no model
  swap, and no further Gemini calls were made after this run.

### Cumulative (additive merge, all prior per-case scores preserved exactly)

Unique scored cases across all runs. Note: syn-004
context_precision was already scored 1.0 in the Dec 23 after-reset
run and scored 1.0 again in this batch — it is counted **once**
below, not twice.

| Case | faithfulness | answer_relevancy | context_precision |
|---|---|---|---|
| syn-001 | null | null | 1.0 |
| syn-002 | 1.0 | 0.9145 | null |
| syn-003 | 1.0 | 0.8869 | null |
| syn-004 | 0.7143 | 0.8962 | 1.0 |
| syn-005 | null | 0.8481 | 1.0 |
| syn-006 | 1.0 | null | null |

| Metric (ragas 0.4.4) | n scored (of 17 saved answers) | Mean over scored cases only |
|---|---|---|
| faithfulness | 4 / 17 | **0.9286** |
| answer_relevancy | 4 / 17 | **0.8864** |
| context_precision | 3 / 17 | **1.0** |

- **Bottom line:** RAGAS cumulative partial — faithfulness 4/17,
  answer_relevancy 4/17, context_precision 3/17, labeled as above.
  Still not a full-set measurement; the daily free-tier cap
  (20/day) remains the blocker; a paid-tier key remains the
  durable fix.
