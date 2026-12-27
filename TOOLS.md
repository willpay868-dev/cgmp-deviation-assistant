# TOOLS.md — Tool Ledger, cGMP Deviation Investigation Assistant

Built Dec 21, 2026. Local only: no signups, no spend, no deploys, no
publishing, no GitHub push, no git commit.

Sibling patterns checked and reused: `itc-langgraph-port/` (project-local
`.venv`, pinned `langgraph==1.3.5`) and `itc-rag/` (stdlib local RAG +
fail-closed eval discipline). Neither sibling used `google-adk` or
`langchain-google-genai` in its own code (google-adk appears only in the
third-party `ai-engineering-from-scratch` reference repo), so the backend
uses `langchain-google-genai` and the frontend uses the direct
`@ai-sdk/google` provider.

## A. Added locally today — installed and verified

### Python (venv: `.venv/`, Python 3.12.3)

Verified: `.venv/bin/python -c "import fastapi, langgraph, ragas"` OK;
exact versions read from package metadata:

| Package | Version |
|---|---|
| fastapi | 0.168.4 |
| uvicorn | 0.58.0 |
| langgraph | 1.3.5 |
| langchain-google-genai | 4.6.1 |
| ragas | 0.4.4 |
| datasets | 5.2.0 |
| python-dotenv | 1.2.4 |
| psycopg[binary] | 3.3.10 |
| pgvector (Python client) | 0.5.1 |
| fastembed | 0.10.0 |
| onnxruntime (fastembed runtime) | 1.32.0 |

Full transitive freeze saved in `requirements-lock.txt` (116 packages).

Verified end-to-end locally:
- `GET /health` → `{"status":"ok", ... "mode":"stub-local-only"}`
- `POST /investigate` → structured checklist shape, `status:"stub"`,
  no LLM call, no credentials
- `POST /generate` → generation path (`app/generation.py`),
  FAIL-CLOSED verified Dec 22, 2026 via TestClient: with
  `GEMINI_MODEL=gemini-3.5-flash` loaded from `.env` and no API key
  in the environment, returns `status:"stub"`,
  `api_key_present:false`, and makes NO API call (see Generation
  section below)
- `eval/run_eval.py` validates the 20 SYNTHETIC cases / 20-doc corpus
  (updated Dec 22, 2026); retrieval hit-rate scoring lives in
  `eval/run_retrieval_eval.py` — see the pgvector section below

### Frontend (Next.js, `frontend/`)

Scaffolded with `create-next-app@latest` (TypeScript, App Router,
src-dir, `@/*` alias, no Tailwind, ESLint, npm):

| Package | Version |
|---|---|
| next | 16.5.3 |
| react / react-dom | 19.3.1 |
| ai (Vercel AI SDK) | ^7.1.17 |
| @ai-sdk/google | ^4.0.148 |

Verified: `npm run build` passes, including the new dynamic route
`ƒ /api/chat`.

AI wiring (`frontend/src/app/api/chat/route.ts`):
- **Default path: DIRECT Google provider** — `@ai-sdk/google` reads
  `GOOGLE_GENERATIVE_AI_API_KEY` from env (server-side only).
- Model comes from the `GEMINI_MODEL` env var. **No model ID is
  hardcoded in code** — the pasted example IDs (`gemini-4-argon`,
  `google/gemini-3.8-flash`) were not used. Will picked
  **gemini-3.5-flash** on Dec 22, 2026; it is set as the
  `GEMINI_MODEL` value in `.env.example` / `frontend/.env.local.example`
  (see Generation section below).
- Without both env vars set, the route returns a 503 stub and makes
  **no API call**. No call happens at build time.
- Build note: Next 16 + cacheComponents rejected `runtime`/`dynamic`
  route segment config exports; they were removed (handler is POST,
  on-demand by nature). First build attempt failed on that; fixed and
  rebuilt clean.

### Vector DB — pgvector, self-hosted (added Dec 22, 2026)

Will picked **pgvector — self-hosted, free — over Pinecone** on
Dec 22, 2026. Pinecone was NOT chosen; no Pinecone account exists and
none was created.

Route used: **native install** (Docker route not needed). One apt
mirror (mirror.cogentco.com) failed during `apt-get update`, but the
azure.archive.ubuntu.com indexes were current and the install
succeeded from the stock Ubuntu repos:

| Component | Version |
|---|---|
| PostgreSQL | 16.16 (Ubuntu 16.16-0ubuntu0.24.04.1) |
| pgvector (postgresql-16-pgvector) | 0.6.0-1ubuntu0.1 (extension version 0.6.0) |
| psycopg[binary] | 3.3.10 |
| pgvector Python client | 0.5.1 |

- Service: cluster `16/main`, port 5432, status online.
  Start: `service postgresql start` · Stop: `service postgresql stop`
  · Status: `pg_lsclusters`
- Database `cgmp_deviation`, local dev user `cgmp`. The local-only
  password lives only in the project's `.env` (gitignored, chmod 600)
  — never in chat, memory, or this file.
- `CREATE EXTENSION vector` verified in `cgmp_deviation`.
- Ingest: `.venv/bin/python -m app.ingest` (`make ingest`) loaded
  **20 SYNTHETIC docs** into `documents`, idempotent (drops and
  recreates the table; dimension follows the active backend —
  final state `vector(384)`, semantic backend).
- Retrieval: `app/retrieval.py` — top-k by cosine distance (`<=>`).
  Eval: `eval/run_retrieval_eval.py` (`make eval-retrieval`).

### Embeddings — local semantic model (Will's pick Dec 22, 2026)

Will picked **local free embeddings + gemini-3.5-flash for
generation** on Dec 22, 2026. Wired the same day:

- **Default backend (`EMBEDDING_BACKEND=fastembed`): fastembed
  0.10.0 · BAAI/bge-small-en-v1.5** — real semantic embeddings,
  ONNX, 384-dim, L2-normalized, computed entirely locally on CPU.
  Public HuggingFace download, NO account/token. Model cache lives
  in the project-local `.model-cache/` (gitignored; fastembed's
  default /tmp cache is wiped on VM restart). Passages embed via
  `embed()`, queries via `query_embed()` (bge query prefix).
  Verified locally Dec 22, 2026: embeds text at dim 384, unit norms,
  sensible cosine between related texts.
- **Comparison baseline (`EMBEDDING_BACKEND=tfidf`):** the original
  deterministic TF-IDF stand-in (`app/embeddings.py`: corpus-built
  vocabulary + smoothed IDF, sublinear TF, L2-normalized,
  dim = 335) — kept behind the flag for the metrics comparison.
  Select via `make ingest-tfidf` / `make eval-retrieval-tfidf`.
- Measured Dec 22, 2026 on the 20 synthetic cases (full table in
  `eval/METRICS.md`): **semantic (bge-small-en-v1.5): hit-rate@1 =
  20/20 (1.000), hit-rate@3 = 20/20 (1.000); TF-IDF stand-in:
  hit-rate@1 = 20/20 (1.000), hit-rate@3 = 20/20 (1.000)**. Both
  saturate this small, topically distinct synthetic corpus, so the
  eval cannot discriminate between them — these are local
  synthetic-corpus numbers, NOT production RAGAS scores.

### Generation — gemini-3.5-flash, LIVE via the vault connector helper (Dec 22, 2026)

- **Will's pick (Dec 22, 2026): generation model =
  gemini-3.5-flash.** Set as `GEMINI_MODEL=gemini-3.5-flash` in
  `.env`, `.env.example`, and `frontend/.env.local.example`.
- **Key architecture (rewired Dec 22, 2026):** Will's Gemini key
  lives ONLY in the Secure Vault, registered with the
  `custom.google-gemini` connector. The vault never returns the
  raw key, so **this project never holds a key** — no key in any
  file, env var, command argument, or log, and
  `GOOGLE_GENERATIVE_AI_API_KEY` stays a placeholder in the
  examples and unset in `.env`. Live generation goes through
  **`app/gemini_transport.py`**, which subprocess-calls the
  connector helper
  (`~/workspace/custom-connectors/custom.google-gemini/bin/gemini_api.py generate`);
  the runtime swaps in the real credential on approved requests
  to generativelanguage.googleapis.com. The earlier
  langchain-google-genai path needed a raw key in the environment
  and can never work under this architecture — it was removed.
  `app/generation.py` delegates to the transport and still fails
  CLOSED: helper unavailable or call error → stub/error dict, no
  fabricated answer. Transport error handling follows the
  connector doc: 503 → wait ~25s, retry once; 404/401/403 →
  report, never improvise.
- **LIVE TEST PASSED Dec 22, 2026** (Will approved the live test
  + RAGAS scoring the same day): access first proven with the
  harmless `list-models` read (50 models, gemini-3.5-flash
  listed). One grounded RAG case (syn-001, pgvector bge-small
  retrieval, top doc-001): gemini-3.5-flash answered in **21.43s**,
  cited [doc-001], covered all 4 expected points, and stayed
  within the retrieved context (manual check). Full record:
  `eval/live_test_result.md`.
- **RAGAS scoring attempted Dec 22, 2026 — generation partial,
  judging blocked, NO scores measured:** generation produced
  17/20 answers (syn-014/syn-020 excluded on HTTP 429, syn-018 on
  HTTP 503 after one retry), but every judge call then failed with
  HTTP 429 — the Gemini free-tier **daily** quota (20 requests/day
  per the API error) was exhausted. All three metrics
  (faithfulness, answer_relevancy, context_precision) are recorded
  as not measured (n_scored = 0) in `eval/ragas_results.md` and
  the RAGAS section of `eval/METRICS.md`; nothing was defaulted
  or fabricated, and no calls were made after the 429 hard stop.
  Rerun after the daily reset:
  `eval/run_ragas.py --skip-generate --limit 17` (judge volume
  still exceeds 20/day for the full set — subset or paid tier).
  Judge LLM and generation both ran through the same helper
  transport; RAGAS embeddings = the local bge-small model.
  Synthetic corpus, local retrieval — NOT production metrics.

### Files scaffolded (not run anywhere)

- `docker-compose.yml` — `pgvector/pgvector:pg16` db + api service
- `Dockerfile` — python:3.12-slim API image (not built)
- `.env.example` / `frontend/.env.local.example` — placeholders only,
  no real secrets
- `Makefile` — setup / run / eval / test targets
- `eval/` — README, `METRICS.md` (two-approach comparison table),
  `run_eval.py` dataset validator, `run_retrieval_eval.py`,
  `synthetic_qa.jsonl` (20 invented SYNTHETIC Q&A pairs) +
  `synthetic_corpus.jsonl` (20 SYNTHETIC docs; no real employer data)

## B. Account / decision-gated — NOT done

| Item | Why gated |
|---|---|
| Docker install | Still NOT installed on this VM — and no longer needed for the vector DB: pgvector runs natively (see section A). compose/Dockerfile remain scaffold-only. |
| ~~Pinecone signup vs self-hosted pgvector~~ | DECIDED Dec 22, 2026: pgvector, self-hosted, free. Pinecone NOT chosen — no account exists. Moved to section A. |
| ~~Embedding model choice~~ | DECIDED Dec 22, 2026: local free semantic embeddings — fastembed · BAAI/bge-small-en-v1.5 (section A). (Context: checked Dec 22, 2026 via the registered Gemini connector `list-models`, 50 models — NO embedding model is listed on Will's key, so the local route also avoids testing an unlisted Gemini embedding endpoint, which would have needed a live-call go-ahead.) TF-IDF stand-in kept as comparison baseline. |
| ~~GEMINI_MODEL choice~~ | DECIDED Dec 22, 2026: gemini-3.5-flash, set in `.env`/examples (section A). (Verified listed on Will's key via connector `list-models` Dec 22, 2026 — gemini-3.5-flash, gemini-3.8-flash, gemini-4-argon, gemini-4-neon all listed; listing is availability, not a test call. gemini-3.5-flash is the only one with a prior successful test call on record, Dec 14, 2026.) |
| ~~Live Gemini generation call~~ | DONE Dec 22, 2026 at Will's approval — via the vault connector helper (`app/gemini_transport.py`); the key was never placed in the environment or any file. Live test passed. RAGAS judging remains blocked by the free-tier daily quota (20/day) until it resets — see section A (Generation). |
| Langfuse free-tier signup | Will's tap. Only placeholder env keys exist; no account, no tracing wired. |
| Vercel signup / hosting deploy | Will's tap. Nothing deployed. |
| Vercel AI Gateway path | Alternative for later only — Gateway needs a Vercel account/billing. The direct `@ai-sdk/google` path is the default (see A). |
| Cloud Run / Vertex AI Agent Engine deploy | Separate explicit approval required per deploy. None done. |
| GitHub push / git commit | Not done — project is not committed. |
