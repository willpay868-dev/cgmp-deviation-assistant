# cGMP Deviation Investigation Assistant — with a Deterministic Verification Gate

**Status: synthetic data, not production, not validated,
never used at a real plant, never connected to any QMS.**
The code is published in this repository as proof of work; the
system itself is not deployed or hosted anywhere. It was built and
evaluated locally.

## What this is

A retrieval + drafting system for one narrow job — cGMP deviation
investigations for **temperature / sterilization excursions only**,
from **batch records and temperature/sensor logs only** — built
around the piece that makes it different:

**The drafting isn't the invention. The gate is.**

General AI tools write fluently whether or not the evidence supports
what they wrote. In a deviation record, an unsupported claim is a
data-integrity problem. So before any draft can be released, a
deterministic gate breaks it into individual claims and checks each
one:

1. **Citation existence** — every cited source is a real record in
   the evidence set.
2. **Citation support** — the cited record actually contains the
   value, time, equipment, and batch the claim asserts. A claim with
   no verifiable fact is unverifiable and fails.
3. **Evidence sufficiency** — all required elements of a
   temperature-excursion investigation are present (equipment, batch,
   peak temperature, excursion window, required limit, disposition,
   QA notification).

If anything is missing or unsupported, the gate **blocks the draft**,
outputs a specific missing-evidence list, and writes nothing. If
everything passes, the draft still is not released until a **named
human signs off**. The gate contains no LLM and no QMS interface —
deterministic code owns every pass/block decision.

Architecture: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
Upgrade history: [`UPGRADE-REPORT-2026-12-26.md`](UPGRADE-REPORT-2026-12-26.md).

## Run it

```bash
make setup              # venv + pip install (once)
.venv/bin/pip install -r requirements-dev.txt   # pytest / ruff / bandit

# End-to-end gated pipeline (offline, deterministic):
.venv/bin/python -m app.pipeline eval/pipeline_case_release.json --sign-off "W. Chase"
.venv/bin/python -m app.pipeline eval/pipeline_case_blocked.json   # blocks, names what's missing

# Gate evaluation (gated vs ungated plain-RAG path):
make gate-eval

# Tests + lint + security scan:
make test-pytest        # 22 tests
make lint               # ruff, clean on the gate code
make security           # bandit, clean on the gate code

# Retrieval stack (local PostgreSQL/pgvector):
service postgresql start
make ingest             # load the synthetic corpus (bge-small embeddings)
make eval-retrieval     # hit-rate eval (see eval/METRICS.md)
```

## Measured results (all local, all synthetic, all labeled)

**Gate evaluation** — 12 synthetic cases with ground truth by
construction, gated vs the ungated plain-RAG path
(`eval/gate_eval_results.md`, method in `eval/run_gate_eval.py`):

| Metric | Gated | Ungated |
|---|---|---|
| Unsupported-claim rate on released drafts | **0.000** (0/20 claims) | 0.074 (4/54 claims) |
| Abstention recall — evidence removed (n=4) | **1.000** (4/4 blocked) | 0.000 |
| Release rate — evidence complete (n=4) | **1.000** (4/4) | 1.000 |
| Missing-element list exact match (n=4) | **4/4** | — |

Small n, hand-authored fixtures, author bias — these measure this
gate on this fixture set, nothing more. The NSF pitch targets
(unsupported-claim <2%, abstention ≥85%, release ≥80%) are **targets,
not results**; the measured values above are what was actually run.

**Retrieval** (pgvector, synthetic corpora — `eval/METRICS.md`):
v2 set, 36 paraphrased cases over 44 docs with near-neighbor
distractors — bge-small hit@1 **30/36** vs TF-IDF baseline **23/36**
(hit@3: 33/36 vs 29/36). The v1 set (20 cases) saturates at 20/20
for both and cannot discriminate.

**RAGAS** (generation quality): **partial only.** Cumulative scored:
faithfulness 0.9286 (n=4/17), answer_relevancy 0.8864 (n=4/17),
context_precision 1.0 (n=3/17). The remaining cases failed on Gemini
free-tier daily quota (HTTP 429) and transport errors across four
runs (Dec 22–26, 2026); no score was ever imputed. Full record:
`eval/ragas_results.md`.

## What's real vs not

- **Real:** the deterministic gate (checks a–c + human sign-off),
  the end-to-end pipeline, local pgvector retrieval with local
  embeddings, the test suite, and every number above with its n.
- **Stubbed / stand-in:** draft composition in the pipeline is a
  deterministic template composer (`app/drafter.py`), not the LLM —
  chosen so the pipeline runs offline and reproducibly. The live
  Gemini generation path (`app/generation.py`, via the Secure Vault
  connector, fail-closed) exists separately; drafts from any source
  enter the gate as structured claims.
- **Not built:** any QMS integration (deliberately — the gate never
  writes to a QMS), any deployment, any hosting. The Next.js
  `frontend/` is a scaffold from the original capstone, unrelated to
  the gate pipeline.
- **Never:** real plant data, a real customer, revenue, or any use
  outside this machine.

## Layout

- `app/` — gate (`gate.py`, `facts.py`), drafter, pipeline,
  retrieval, embeddings, ingest, generation (see architecture doc)
- `eval/` — corpora (v1/v2), retrieval eval, gate cases + gate eval,
  RAGAS harness + results, pipeline demo cases
- `tests/` — pytest suite (22 tests, no mocks of code under test)
- `docs/ARCHITECTURE.md` — component map and precise gate semantics
- `.github/workflows/ci.yml` — CI quality gates, authored and staged
  locally only; this repo has never been pushed
- `TOOLS.md` — tool ledger from the original build

## Background

Built by Will Chase (ITC Consultance LLC, Philadelphia) — background
technician-side: Manufacturing Technician III, AstraZeneca
(Feb 2025–Dec 22, 2025), 3+ years cGMP across employers; worked the
autoclaves and lyophilizers this system's scenario family is drawn
from. Positioning: **automated-ready, not autonomous** — the AI
narrows and drafts, deterministic code verifies, a human decides.
