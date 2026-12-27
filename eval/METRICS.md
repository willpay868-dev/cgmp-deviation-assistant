# Metrics — Retrieval Approaches Compared

## Eval v2 — harder set, approaches now separate (Dec 22, 2026)

Built because v1 (below) saturated at 20/20 for both approaches and
could not discriminate. V2 = `synthetic_corpus_v2.jsonl` (**44 docs**:
the original 20 verbatim + 24 near-neighbor distractor docs sharing
keywords with their neighbors — e.g. cold-storage warming vs room
temperature excursion vs sensor drift; training-record-incomplete vs
untrained operator; sterilizer completed-but-low-hold-temperature and
biological-indicator growth vs aborted cycle; label reconciliation vs
line clearance vs clearance-without-independent-check; water alert vs
action limit; OOS vs out-of-trend) and `synthetic_qa_v2.jsonl`
(**36 paraphrased cases**, synonyms instead of title/keyword copy
where feasible; targets cover all 20 originals + 16 distractors).
All SYNTHETIC, authored locally; no real SOP/company data.

Measured Dec 22, 2026 by `eval/run_retrieval_eval.py --dataset v2`
against the local PostgreSQL 16 + pgvector store (same plain top-k
membership harness, inspected: **no scoring overrides, no forced
passes**):

| Approach | Embedding | Dim | Hit-rate@1 | Hit-rate@3 |
|---|---|---|---|---|
| TF-IDF stand-in (baseline) | Deterministic local TF-IDF built on the v2 corpus vocabulary — keyword vectors, NOT semantic | 563 | **23/36 = 0.639** | **29/36 = 0.806** |
| Local semantic model (default) | **fastembed 0.10.0 · BAAI/bge-small-en-v1.5** (ONNX, local CPU; passages `embed()`, queries `query_embed()`) | 384 | **30/36 = 0.833** | **33/36 = 0.917** |

So on this harder authored set the semantic model separates from the
keyword baseline (+7 cases @1, +4 @3), and neither saturates.

Failure examples (raw top-3 as printed):
- TF-IDF missed @3 on 7: syn2-013 (target doc-006 OOS; top
  doc-031/017/038), syn2-014 (doc-036 OOT; doc-006 ranked first),
  syn2-015 (doc-007 cleaning verification), syn2-019 (doc-017 EM
  excursion), syn2-020 (doc-039 glove fingertip), syn2-029 (doc-015
  data-entry correction), syn2-034 (doc-019 foreign material).
  Paraphrases with few shared keywords ("stickers", "spore vial",
  "creeping") are exactly where keyword vectors fail.
- bge-small missed @3 on 3: syn2-011 (doc-005 label reconciliation,
  asked as "stickers … do not add up"; top doc-014/013/025),
  syn2-019 (doc-017 EM excursion; top doc-037/024/007), syn2-036
  (doc-020 overdue deviation/CAPA effectiveness; top doc-011/007/014).
  Rank-2/3 near-misses: syn2-015, syn2-031 (doc-016 ranked behind its
  distractor doc-043), syn2-014 (doc-036 at rank 3).
- Both missed syn2-019 and syn2-036 @3 — candidate cases to inspect
  before any future tuning; do not tune the dataset to the model.

Commands: `make eval-v2` (validate) · `make eval-retrieval-v2-tfidf` ·
`make eval-retrieval-v2` · `make eval-v2-all` (both, then restores
the v1 semantic store via `make ingest` — the final state left after
these runs, re-verified v1 semantic 20/20).

Caveats: synthetic, hand-authored questions and distractors (author
bias is real — the same hand wrote docs and questions), 44 docs is
still tiny vs a real corpus, single target doc per case. These are
local retrieval hit-rates, **NOT production metrics and NOT RAGAS
scores**; generation/RAGAS/Langfuse/deploy remain gated and unrun.

## Eval v1 — original easy set (baseline, preserved untouched)

Measured Dec 22, 2026 by `eval/run_retrieval_eval.py` against the local
PostgreSQL 16.16 + pgvector 0.6.0 store, on the 20 labeled SYNTHETIC
Q&A cases / 20-doc SYNTHETIC corpus (`synthetic_qa.jsonl`,
`synthetic_corpus.jsonl`). The scoring harness is a plain membership
check of each case's mapped target doc against the raw top-k ids
returned by cosine distance (`<=>`) — inspected: **no scoring
overrides, no forced passes**; raw counts are printed by the script.

## Side-by-side

| Approach | Embedding | Dim | Hit-rate@1 | Hit-rate@3 |
|---|---|---|---|---|
| TF-IDF stand-in (baseline) | Deterministic local TF-IDF (corpus vocabulary, smoothed IDF, sublinear TF, L2-normalized) — keyword vectors, NOT semantic | 335 | 20/20 = 1.000 | 20/20 = 1.000 |
| Local semantic model (default) | **fastembed 0.10.0 · BAAI/bge-small-en-v1.5** (ONNX, runs locally on CPU; passages via `embed()`, queries via `query_embed()`) — Will's pick Dec 22, 2026: local free embeddings | 384 | 20/20 = 1.000 | 20/20 = 1.000 |

Commands: `make eval-retrieval-tfidf` (ingest + eval, TF-IDF) ·
`make ingest && make eval-retrieval` (semantic; also restores the
semantic store after a TF-IDF run).

## Honest caveats — read before quoting any number

- Both approaches score a perfect 20/20 on THIS corpus, so this eval
  **cannot discriminate** between them. The corpus is small (20 docs),
  each doc is topically distinct, and the questions were authored from
  the docs — a keyword method is expected to saturate here, and it did.
- These are retrieval hit-rates on synthetic data with local models.
  They are **NOT production metrics and NOT RAGAS scores** (for the
  RAGAS run itself, see the RAGAS section at the end of this file).
- To separate the two approaches, the eval set needed harder cases:
  paraphrased questions, overlapping/similar docs, and distractor
  documents — that dataset expansion is eval v2 above (scoring
  unchanged). V1 remains the preserved baseline.
- Generation: gemini-3.5-flash (Will's pick Dec 22, 2026) is set as
  GEMINI_MODEL. Live generation now runs through the Secure Vault
  connector helper (`app/gemini_transport.py` — the key is never in
  this project) and passed its first live grounded test on
  Dec 22, 2026 (`eval/live_test_result.md`).

## RAGAS generation scoring — attempted Dec 22, 2026 (separate from retrieval above)

- **Setup:** ragas 0.4.4; metrics `faithfulness`,
  `answer_relevancy`, `context_precision`; generation AND judge =
  gemini-3.5-flash via the vault connector helper; RAGAS embeddings
  = local fastembed BAAI/bge-small-en-v1.5; dataset = v1 20-case
  synthetic set, pgvector bge-small retrieval, top-3 contexts.
- **Generation:** 17/20 answers generated and saved
  (`eval/ragas_answers.json`). Excluded with reasons: syn-014
  (HTTP 429 quota), syn-018 (HTTP 503 after one retry), syn-020
  (HTTP 429 quota).
- **Judging: 0/17 scored — no RAGAS scores were measured.** Every
  judge call failed with HTTP 429: the Gemini free-tier **daily**
  generate-content quota (limit 20/day per the API error, retry in
  ~13h) was exhausted by the day's earlier calls. All three metrics
  are recorded as not measured (n_scored = 0, n_failed = 17) in
  `eval/ragas_results.md` / `eval/ragas_raw.json` — no score was
  defaulted or fabricated, and no further calls were made after
  the 429 hard stop.
- **Rerun path:** after the daily quota resets,
  `.venv/bin/python eval/run_ragas.py --skip-generate --limit 17`
  scores the saved answers only; judge-call volume (~4/case) still
  exceeds a 20/day free-tier allowance for the full set, so a
  smaller labeled subset or a paid-tier key is the realistic route.
  Any scores produced later must carry their actual n.
- **Dec 23, 2026 subset rerun — still not measured.** Will approved
  scoring exactly 5 saved answers (RAGAS subset n=5 of 17 saved
  answers (20-case synthetic set), gemini-3.5-flash judge via vault
  connector, local bge-small embeddings, synthetic corpus only —
  NOT production metrics). Run ~01:40 ET Dec 23 with
  `--skip-generate --limit 5` (syn-001…syn-005): **0/5 scored** —
  all 15 judge jobs failed HTTP 429; the daily free-tier quota
  (limit 20/day) had NOT yet reset (API: retry in ~1h17m–1h18m,
  reset expected ~03:00 ET Dec 23), and some calls hit the
  per-minute limit (5/min). No retry/rerun/model swap was made
  after the 429 hard stop. RAGAS remains **not measured** for all
  three metrics; full detail in `eval/ragas_results.md`.
- Synthetic corpus, local retrieval — even once measured, these
  would be development scores, NOT production metrics.
- **Dec 23, 2026 after-reset subset run (~04:26 ET, scheduled) —
  partial, effectively not measured.** Same labeled subset (RAGAS
  subset n=5 of 17 saved answers (20-case synthetic set),
  gemini-3.5-flash judge via vault connector, local bge-small
  embeddings, synthetic corpus only — NOT production metrics),
  quota guard verified (serialized, one judge start per 13s,
  max_workers=1, max_retries=1), Postgres restarted, list-models
  pre-check passed, judge_call_count=19. Results: faithfulness
  0/5 scored (not measured), answer_relevancy 0/5 scored (not
  measured), context_precision 1/5 scored (syn-004 = 1.0; mean 1.0
  over n=1 only — not a usable aggregate). The other 14
  metric-cases were NaN → failed/excluded, no score imputed. The
  run's console log was lost in a service/VM restart, so the NaN
  failure reason (429 vs other) is unconfirmed and not asserted;
  no rerun was made. `make test` / `make eval` pass; no key-like
  strings in the tree. Full detail in `eval/ragas_results.md`.
- **Dec 24, 2026 subset run (scheduled 05:17 ET) — PARTIAL, first
  scores measured, then HTTP 429.** Smaller labeled subset at
  Will's Dec 23 approval: RAGAS subset n=3 of 17 saved answers
  (20-case synthetic set), gemini-3.5-flash judge via vault
  connector, local bge-small embeddings, synthetic corpus only —
  NOT production metrics. Run with `--skip-generate --limit 3`
  (syn-001…syn-003), quota guard verified (serialized, one judge
  start per 13s, max_workers=1, max_retries=1), Postgres restarted,
  list-models pre-check passed (50 models, gemini-3.5-flash
  present), judge_call_count=20, full log persisted to
  `eval/ragas_run_2026-12-24.log`. Results (means are over scored
  cases only, n stated — never full-subset scores): faithfulness
  **1.0 over 2/3 scored** (1 failed), answer_relevancy **0.9007
  over 2/3 scored** (1 failed), context_precision **1.0 over 1/3
  scored** (2 failed). Per-case: syn-001 context_precision 1.0
  (other two null); syn-002 faithfulness 1.0, answer_relevancy
  0.9145, context_precision null; syn-003 faithfulness 1.0,
  answer_relevancy 0.8869, context_precision null. Failed jobs from
  the persisted log: Job[0] helper failure (traceback truncated at
  the urllib open call, ~60s), Job[1] HTTP 503, Job[5] + Job[8]
  HTTP 429 (daily free-tier limit 20, retry ~21h34m). No rerun /
  extra Gemini calls after the 429 hard stop. `make test` /
  `make eval` pass; no key-like strings in the tree. Full detail
  in `eval/ragas_results.md`.
- **Dec 26, 2026 batch run (scheduled 05:15 ET) — PARTIAL,
  syn-004–006, then HTTP 429.** Approved by Will Dec 25, 2026
  (the `--cases` fix and this re-queue). Label: RAGAS cumulative
  partial, gemini-3.5-flash judge via vault connector, local
  bge-small embeddings, synthetic corpus only — NOT production
  metrics. Run with `--skip-generate --cases syn-004,syn-005,syn-006`
  (no regeneration), `--cases` fix and quota guard verified first
  (serialized, one judge start per 13s, max_workers=1,
  max_retries=1), Postgres restarted, list-models pre-check passed
  (50 models, gemini-3.5-flash present), judge_call_count=21, full
  log persisted to `eval/ragas_run_2026-12-26.log`. Batch results
  (means over scored cases only): faithfulness **0.8572 over 2/3**,
  answer_relevancy **0.8721 over 2/3**, context_precision **1.0
  over 2/3**. Per-case: syn-004 faithfulness 0.7143,
  answer_relevancy 0.8962, context_precision 1.0; syn-005
  answer_relevancy 0.8481, context_precision 1.0 (faithfulness
  null); syn-006 faithfulness 1.0 (other two null). Failed jobs
  from the persisted log: Job[3] helper transport failure
  (traceback truncated at the urllib open call), Job[7] + Job[8]
  HTTP 429 (daily free-tier limit 20, retry ~21h33m). No rerun /
  extra Gemini calls after the 429 hard stop. **Cumulative
  (additive, prior per-case scores preserved exactly; syn-004
  context_precision 1.0 counted once — scored Dec 23 and again
  this batch): faithfulness 0.9286 over 4/17 scored,
  answer_relevancy 0.8864 over 4/17 scored, context_precision
  1.0 over 3/17 scored.** Full detail in `eval/ragas_results.md`.
