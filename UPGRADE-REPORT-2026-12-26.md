# Upgrade Report — cGMP Deviation Assistant → Flagship Package

**Date:** Dec 26, 2026 · **Scope:** LOCAL ONLY — nothing deployed,
hosted, pushed, published, or sent. No spend, no new accounts.
**Standard aimed at:** the packaging discipline of Dan Herman's
"Enterprise Clinical Copilot" post (live end-to-end app, architecture
docs, eval results, CI quality gates, public-repo-ready) — applied
locally, with this system's honest limits labeled instead of hidden.

---

## 1. Audit of what was on disk (before touching anything)

Verified by direct inspection Dec 26, 2026:

- `app/` — `main.py` (FastAPI stub: /health, /investigate shape,
  /generate), `embeddings.py` (fastembed bge-small-en-v1.5 local
  384-dim + TF-IDF baseline backend), `ingest.py`, `retrieval.py`
  (pgvector cosine top-k), `generation.py` + `gemini_transport.py`
  (live Gemini via Secure Vault connector helper, fail-closed; key
  never in the project).
- `eval/` — corpora v1 (20 docs) + v2 (44 docs incl. 24 near-neighbor
  distractors), QA sets v1 (20) + v2 (36), retrieval eval harness,
  RAGAS harness + answers + results, live-test records, METRICS.md.
- `frontend/` — Next.js scaffold with a `.next/` build tree (~most of
  the project's 1.7 GB on disk). Unrelated to the gate pipeline.
- Docker scaffolding (`Dockerfile`, `docker-compose.yml`) — the
  running route is the native PostgreSQL 16.16 + pgvector 0.6.0
  install, not Docker.
- **Not a git repository** (confirmed: `git status` → not a repo).
  Nothing has ever been pushed from this directory.

### Verification vs the known state I was handed

| Claim | Verdict |
|---|---|
| Retrieval hit@1 30/36 (bge-small) vs 23/36 (TF-IDF), v2 | **Confirmed** — `eval/METRICS.md`, measured Dec 22, 2026, harness inspected at the time (no overrides) |
| RAGAS cumulative partial: faithfulness 0.9286 (4/17), answer_relevancy 0.8864 (4/17), context_precision 1.0 (3/17) | **Confirmed** — `eval/ragas_results.md` cumulative table, Dec 26 batch run; failures were transport truncation + HTTP 429 daily quota |
| `--cases` fix applied Dec 25–26 | **Confirmed** — Dec 26 run used `--cases syn-004,syn-005,syn-006` successfully |
| The deterministic gate is NOT built | **Confirmed** — no gate code existed anywhere in the tree; it lived only in the NSF pitch and the Dec 26 Muda one-pager |
| "Public browser demo" | Present as the Next.js frontend scaffold + Vercel AI SDK route; **not modified** by this upgrade |

No discrepancies found between the handed-over state and the disk.

---

## 2. What was built

### 2.1 The gate — `app/gate.py` + `app/facts.py` (the centerpiece)

A deterministic verification layer between draft generation and
release. No LLM anywhere in it; deterministic code owns every
pass/block decision.

- **Fact extraction (`app/facts.py`)** — fixed regexes extract typed
  facts from any text: temperatures (°C, incl. negatives), clock
  times (HH:MM), durations (normalized to minutes), equipment ids
  (AC-/LYO-/CR-/FRZ-/OVN-/STM-###), batch ids (B-####, LOT-…). The
  same extractor runs on claim text and on evidence text, so support
  is a set-membership check, not a judgment call.
- **Check (a) — citation existence:** every claim must cite ≥1
  record; every cited id must exist in the evidence set.
- **Check (b) — citation support:** every fact asserted in the claim
  text must appear in the union of its cited records (a fact pulled
  from a different record than the one cited fails). A claim
  asserting **no** verifiable fact is **unverifiable** and fails —
  the gate only releases claims whose factual content it can check.
  This is what stops an invented root-cause sentence.
- **Check (c) — evidence sufficiency:** seven required elements for
  a temperature/sterilization-excursion investigation, each a
  deterministic predicate: `equipment_id`, `batch_id`,
  `peak_temperature`, `excursion_window`, `required_limit`,
  `disposition_action`, `qa_notification`. Missing elements are
  named, one per line, in the block report.
- **Block semantics:** any failure → verdict `blocked`, a specific
  problem list, and **nothing is written** except the local block
  report. A blocked draft cannot be signed off (raises).
- **Human sign-off, modeled explicitly:** a passing draft is
  `awaiting_signoff`. `sign_off(result, approver, decision)` requires
  a named human and an approve/reject decision → `released` /
  `rejected`. No name, no release.
- **No QMS:** the gate and pipeline contain no QMS interface of any
  kind. A "release" is a local JSON artifact under `runs/` whose
  header reads "LOCAL DRAFT RELEASE — SYNTHETIC DATA — NOT A QMS
  RECORD."

### 2.2 Deterministic drafter — `app/drafter.py`

Template composer that builds structured claims from extracted
evidence facts. It only asserts facts it found, so complete evidence
yields a fully supported 5-claim draft and partial evidence yields a
shorter draft the gate then blocks on sufficiency. Purpose: the
pipeline runs end-to-end offline and reproducibly. The live Gemini
path is unchanged and separate; drafts from any source enter the
gate as structured claims.

### 2.3 End-to-end pipeline — `app/pipeline.py`

retrieval (deterministic token-overlap ranking over the case's
records) → draft → gate → sign-off/release, over a case JSON file,
writing run artifacts to `runs/`.

### 2.4 Gate evaluation — `eval/run_gate_eval.py` + `eval/gate_cases.jsonl`

12 synthetic cases, ground truth by construction: 4 complete, 4
evidence-removed, 2 corrupted-value, 1 fabricated citation, 1
unsupported narrative claim (54 claims total, 4 ground-truth
unsupported). Gated path vs ungated plain-RAG path (release
everything, check nothing) computed from the same labels.

### 2.5 Quality gates (local equivalents of the Herman standard)

- `tests/` — pytest suite (see §4).
- `requirements-dev.txt` — pytest 9.2.0, ruff 0.17.8, bandit 1.9.4
  (installed into the project venv Dec 26, 2026).
- `.github/workflows/ci.yml` — GitHub Actions workflow running the
  same checks; **authored and staged locally only — never pushed.**
- Makefile targets added: `test-pytest`, `lint`, `security`,
  `gate-eval`, `pipeline-demo`. Legacy `make test` still passes.

### 2.6 Packaging

- `README.md` — rewritten to flagship standard (what it is, the
  gate, how to run, measured results with n, real-vs-not).
- `docs/ARCHITECTURE.md` — component map (diagram), precise gate
  semantics, evaluation surfaces, hard limits.
- `eval/gate_eval_results.md` — generated by the eval harness.
- `.gitignore` — added `runs/`, `.pytest_cache/`.

---

## 3. End-to-end run evidence (executed Dec 26, 2026)

**Release path** — `python -m app.pipeline eval/pipeline_case_release.json --sign-off "W. Chase"`:
retrieved TL-pipe-001 + BR-pipe-001 → 5 claims composed → gate
verdict **released** after sign-off → artifact
`runs/pipe-001-release.json` (header: NOT A QMS RECORD). Without
`--sign-off`, the same case stops at `awaiting_signoff` and writes
no release (covered by test).

**Block path** — `python -m app.pipeline eval/pipeline_case_blocked.json`
(batch record only; temperature log deliberately absent): 2 claims
composed → gate verdict **blocked**, missing-evidence list exactly:
`peak_temperature`, `excursion_window`, `required_limit` → report at
`runs/pipe-002-blocked.json`; no release artifact.

---

## 4. Measured results (all Dec 26, 2026, all local, all synthetic)

### Gate evaluation (`eval/run_gate_eval.py`, n = 12 cases / 54 claims)

| Metric | Gated | Ungated (plain RAG) | NSF target — TARGET ONLY |
|---|---|---|---|
| Unsupported-claim rate on released drafts | **0.000** (0/20 claims) | 0.074 (4/54 claims) | < 0.02 |
| Abstention recall, evidence removed (n=4) | **1.000** (4/4 blocked) | 0.000 (0/4) | ≥ 0.85 |
| Release rate, evidence complete (n=4) | **1.000** (4/4) | 1.000 (4/4) | ≥ 0.80 |
| Block accuracy, expected-block cases (n=8) | **1.000** (8/8) | — | — |
| Missing-element list exact match (n=4) | **4/4** | — | — |

Read these honestly: 12 hand-authored cases; the same hand wrote the
gate, the fixtures, and the ground truth (author bias is real);
rates move in large steps at this n. They show the gate behaving as
specified on its fixture set — they are not evidence about any real
corpus, and they are **not** the NSF targets restated: the targets
are the right-hand column, labeled as targets.

### Tests — pytest 9.2.0: **22 passed, 0 failed**

Harness audit, as required: the suite contains **no monkeypatching,
no mocks of the code under test, no skips, no xfails**. Tests call
the real gate/drafter/pipeline/eval-harness over committed fixtures.
Breakdown: facts extraction 4, gate + drafter 14, pipeline e2e +
eval-harness reproduction 4. The eval-reproduction test re-runs the
harness and asserts the measured counts above, so the numbers in
this report are the numbers the code produces today.

### Lint — ruff 0.17.8

- New Dec 26 code (`app/facts.py`, `app/gate.py`, `app/drafter.py`,
  `app/pipeline.py`, `eval/run_gate_eval.py`, `tests/`): **all
  checks passed** (7 initial findings in the eval script — import
  sort, unused noqa, implicit string concatenation — were fixed and
  re-verified clean).
- Whole tree (`app/ eval/ tests/`): **19 findings, all pre-existing**
  in files this upgrade did not create (verified by re-run after the
  fixes above): PLW1510 ×2 (`app/gemini_transport.py`, subprocess
  without explicit `check`), EXE001 ×5 (shebang on non-executable
  scripts), RUF100 ×11 (unused `# noqa: E402` in older eval scripts),
  PLR0124 ×1 (`eval/run_ragas.py` NaN self-comparison — an
  intentional NaN test). Pre-existing files were not rewritten to
  chase lint cleanliness; the findings are recorded here instead.

### Security — bandit 1.9.4

- New Dec 26 code: **zero issues** (exit 0).
- Whole `app/`: 6 issues, **all Low severity, all pre-existing**:
  B404/B607/B603 ×5 in `app/gemini_transport.py` (subprocess calls to
  the fixed vault-connector helper path, list-form args, no shell)
  and B101 ×1 in `app/ingest.py` (assert used as a synthetic-data
  guard). No Medium or High findings anywhere.

### Not re-run

- Retrieval eval and RAGAS were **not** re-run in this upgrade: the
  retrieval numbers on record (Dec 22) stand as measured, and RAGAS
  remains quota-blocked on the Gemini free tier (20 calls/day) — its
  cumulative partial stands exactly as recorded in
  `eval/ragas_results.md`. Nothing was estimated in their place.

---

## 5. What is still stubbed or missing

- **Draft generation in the pipeline is the deterministic composer,**
  not an LLM. Wiring live Gemini prose → claim extraction → gate is
  the obvious next build; the gate's claim interface is where it
  attaches. Not done here because the gate had to exist and be
  measured first, and because Gemini calls are quota-bound.
- **Claim structuring from free prose** is not built: the gate
  consumes structured claims (text + citation ids). Turning raw LLM
  prose into claims reliably is future work, and any heuristic there
  must stay deterministic or be labeled as model-assisted.
- **Fact extraction covers five fact types by regex.** Values
  written as words, ranges ("118–120 °C"), or units other than °C
  are not extracted; claims using them read as unverifiable and
  block. Fail-closed, but a real limit.
- **Frontend** is the original Next.js scaffold; it does not talk to
  the gate pipeline. The FastAPI `/investigate` endpoint is still a
  shape stub; the pipeline is CLI-driven.
- **Fixture scale:** 12 gate cases / 44-doc retrieval corpus. A
  credible next step is more cases, ideally authored or reviewed by
  a second pair of eyes (the Muda QA review, if he agrees, is the
  human version of this).
- **RAGAS** remains partial (see §4). A paid-tier key or multi-day
  subset runs are the only honest ways to finish it.
- **No git repo** exists for this directory yet, so there is no
  history, no remote, and the staged CI workflow is inert.

---

## 6. Staged deploy plan — Dan-style, for Will's decision (NOT executed)

What "going live" like the Herman post would actually require, in
order. Every step needs Will's separate go-ahead; none was taken.

1. **Repo:** initialize git here (or copy the package — the Dec 24
   publish shell at `~/workspace/github-publish/cgmp-deviation-assistant/`
   already exists), push to GitHub as a public repo. The staged
   `.github/workflows/ci.yml` activates on first push. *Cost: $0.*
2. **App hosting:** the pipeline is a small Python service. Options:
   - **Google Cloud Run** (fits his GCP/ADK story): API + a small
     managed Postgres (Cloud SQL) or pgvector on a VM. Herman cites
     $500+/mo for his always-on GCP stack; a scale-to-zero Cloud Run
     version of this system is realistically **~$0–25/mo idle**,
     Cloud SQL is the floor cost if kept always-on (~$10–30/mo
     smallest tiers) — figures are shape estimates from public
     pricing pages, not quotes, and must be re-checked at decision
     time.
   - **A single small VPS** (Hetzner/DO-class, ~$5–15/mo shape):
     Postgres+pgvector and the API on one box; simplest, least
     portfolio shine.
3. **Embeddings/generation at runtime:** bge-small runs locally on
   CPU today and can ship in the container ($0). Generation via
   Gemini API needs a key decision — the vault-connector route is a
   local pattern; a hosted deployment needs its own API key and a
   paid tier to escape the 20-calls/day free quota that has blocked
   RAGAS four times.
4. **Demo surface:** a public page with the architecture docs, eval
   results, and a try-it demo over the synthetic corpus (the Herman
   pattern: frictionless trial + cloneable repo + eval numbers).
   His existing public browser demo stays untouched either way.
5. **Labels that must survive deployment:** "synthetic data," the
   measured-n labels, and "not a QMS / not for real deviations"
   notices ship with the demo, not just the repo.

**Recommendation (for Will to overrule):** step 1 (repo + CI) is the
highest value per dollar — it makes the flagship *visible* — and it
is the only step that is free and reversible. Hosting spend should
wait until the repo has been seen by the people it is meant to
impress (recruiters, Muda, NSF reviewers).

---

## 7. Files changed / created by this upgrade

Created: `app/facts.py`, `app/gate.py`, `app/drafter.py`,
`app/pipeline.py`, `eval/gate_cases.jsonl`, `eval/run_gate_eval.py`,
`eval/gate_eval_results.md`, `eval/pipeline_case_release.json`,
`eval/pipeline_case_blocked.json`, `tests/conftest.py`,
`tests/test_facts.py`, `tests/test_gate.py`, `tests/test_pipeline.py`,
`requirements-dev.txt`, `.github/workflows/ci.yml`,
`docs/ARCHITECTURE.md`, `runs/pipe-001-release.json`,
`runs/pipe-002-blocked.json`, this report.
Modified: `README.md` (rewritten), `Makefile` (targets added),
`.gitignore` (runs/, .pytest_cache/), `eval/run_gate_eval.py`
(lint fixes after first run; results unchanged).
Untouched: all pre-existing `app/` modules, the frontend, the
existing public browser demo, every other project.
