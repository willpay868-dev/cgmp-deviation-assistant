# Evaluation — cGMP Deviation Investigation Assistant

**Status: dataset validated + retrieval eval RUN (Dec 22, 2026);
harder eval v2 added and RUN the same day (see v2 section below).**
`run_eval.py` validates the dataset (synthetic-only, unique ids, every
reference resolves). `run_retrieval_eval.py` measures retrieval
hit-rate against the local pgvector store (see Results below).
Both take `--dataset v1|v2` (default v1, unchanged baseline).

## Dataset

`synthetic_qa.jsonl` — 20 hand-written **SYNTHETIC** Q&A pairs (expanded
from 3 on Dec 21, 2026), each with `expected_answer_points` and
`expected_reference_ids`. `synthetic_corpus.jsonl` — 20 matching
**SYNTHETIC** reference docs across 12 categories (environmental,
documentation, equipment, operations, materials, utilities, labeling,
laboratory, cleaning, training, change-control, quality-system), so
retrieval hit-rate@k is computable the day retrieval lands. Invented
for local development only: NOT real SOPs, NOT real deviation reports,
NO AstraZeneca, WuXi, or any other employer's documents, data, names,
lot numbers, or product information.

## Method

- Retrieval hit rate: does the correct synthetic reference case appear
  in the top-k retrieved chunks? — RUN, see Results.
- Answer faithfulness / relevance: scored with RAGAS
  (`faithfulness`, `answer_relevancy`, `context_precision`,
  `context_recall`) once a generation step exists — NOT run yet.
- Commands: `make eval` (dataset validator), `make ingest`,
  `make eval-retrieval` (hit-rate over pgvector).

## Results — Dec 22, 2026 (two approaches compared, read the labels)

Full table + caveats: [`METRICS.md`](METRICS.md).

- Store: PostgreSQL 16.16 + pgvector 0.6.0, native local install,
  20 synthetic docs ingested (final state: `vector(384)`, semantic).
- **Local semantic model (default, Will's pick Dec 22, 2026):**
  fastembed 0.10.0 · BAAI/bge-small-en-v1.5 (ONNX, local, 384-dim) —
  Hit-rate@1: 20/20 = 1.000 · Hit-rate@3: 20/20 = 1.000.
- **TF-IDF stand-in (comparison baseline):** deterministic local
  TF-IDF (335-dim) — Hit-rate@1: 20/20 = 1.000 · Hit-rate@3: 20/20 =
  1.000.
- Measured by `eval/run_retrieval_eval.py`; harness inspected — no
  scoring overrides, raw counts printed.
- Caveat: both approaches saturate on this corpus — it is small
  (20 docs), each doc is topically distinct, and the questions were
  authored from the docs, so this eval cannot discriminate between
  keyword and semantic retrieval and says little about a large,
  overlapping real corpus. These are local synthetic-corpus numbers,
  NOT production metrics and NOT RAGAS scores.

## Eval v2 — harder set (Dec 22, 2026)

V1 saturated (20/20 both approaches), so v2 adds discrimination
pressure, scoring unchanged:

- `synthetic_corpus_v2.jsonl` — **44 SYNTHETIC docs**: original 20
  verbatim (validator asserts this) + 24 near-neighbor distractors
  (`doc-021`–`doc-044`) sharing keywords with neighbors (cold-storage
  warming / sensor drift / humidity vs room temperature excursion;
  signature-log, training-record, shared-login, missing-page vs
  missing signature / untrained operator; completed-but-low-hold and
  biological-indicator vs aborted sterilizer; clearance-without-check,
  illegible/obsolete labels vs reconciliation / line clearance;
  out-of-trend vs OOS; wrong-strength cleaning solution vs cleaning
  verification failure; water action vs alert limit; glove fingertip
  vs EM excursion; damaged container / identity mismatch vs expired /
  wrong component; approved-but-untrained change vs unapproved
  change; overdue CAPA action vs overdue deviation).
- `synthetic_qa_v2.jsonl` — **36 paraphrased SYNTHETIC cases**
  (`syn2-001`–`syn2-036`, synonyms over title/keyword copy where
  feasible), each with `expected_answer_points` +
  `expected_reference_ids`; targets cover all 20 originals + 16
  distractors.
- Commands: `make eval-v2` (validate) · `make eval-retrieval-v2-tfidf`
  · `make eval-retrieval-v2` · `make eval-v2-all` (both backends,
  then restores the v1 semantic store — final state).
- **Results (local PostgreSQL 16 + pgvector, plain top-k membership,
  no overrides): TF-IDF (563-dim, v2 vocabulary) hit@1 23/36 = 0.639,
  hit@3 29/36 = 0.806 · bge-small-en-v1.5 (384-dim) hit@1 30/36 =
  0.833, hit@3 33/36 = 0.917.** The approaches separate and neither
  saturates. Failure examples + caveats: [`METRICS.md`](METRICS.md).
- Caveats: hand-authored synthetic docs/questions (author bias),
  44 docs is still tiny, one target per case. NOT production metrics,
  NOT RAGAS scores. Live Gemini / RAGAS / Langfuse / Vercel / deploy
  remain gated and unrun.

## Rules

- Synthetic / public-safe data only — ever.
- Report metrics exactly as the eval script outputs them; inspect the
  scoring harness for pass-forcing overrides before publishing any
  combined claim.
