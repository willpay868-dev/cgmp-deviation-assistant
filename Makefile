PY := .venv/bin/python

.PHONY: setup run eval test ingest ingest-tfidf eval-retrieval eval-retrieval-tfidf \
	eval-v2 ingest-v2 ingest-v2-tfidf eval-retrieval-v2 eval-retrieval-v2-tfidf eval-v2-all \
	test-pytest lint security gate-eval pipeline-demo

setup:
	python3 -m venv .venv
	.venv/bin/pip install --upgrade pip
	.venv/bin/pip install -r requirements.txt
	cd frontend && npm install

run:
	.venv/bin/uvicorn app.main:app --reload --port 8000

eval:
	$(PY) eval/run_eval.py

test:
	$(PY) -c "import fastapi, langgraph, ragas, fastembed; print('imports ok: fastapi, langgraph, ragas, fastembed')"
	$(PY) -m py_compile app/main.py app/embeddings.py app/retrieval.py app/ingest.py app/generation.py app/gemini_transport.py eval/run_eval.py eval/run_retrieval_eval.py

# Default ingest: local semantic embeddings (fastembed, BAAI/bge-small-en-v1.5, 384-dim)
ingest:
	$(PY) -m app.ingest

# Comparison-baseline ingest: TF-IDF stand-in vectors (own dimension).
# NOTE: ingest drops/recreates the table, so run the matching eval
# right after; re-run `make ingest` to restore the semantic store.
ingest-tfidf:
	EMBEDDING_BACKEND=tfidf $(PY) -m app.ingest

eval-retrieval:
	$(PY) eval/run_retrieval_eval.py

eval-retrieval-tfidf: ingest-tfidf
	EMBEDDING_BACKEND=tfidf $(PY) eval/run_retrieval_eval.py --backend tfidf

# --- Eval v2 (harder: 44 docs incl. 24 near-neighbor distractors,
# 36 paraphrased cases). v1 targets above are unchanged. Ingest
# drops/recreates the table, so run the matching eval right after;
# `make ingest` restores the v1 semantic store (final state).
eval-v2:
	$(PY) eval/run_eval.py --dataset v2

ingest-v2:
	$(PY) -m app.ingest --dataset v2

ingest-v2-tfidf:
	EMBEDDING_BACKEND=tfidf $(PY) -m app.ingest --dataset v2

eval-retrieval-v2: ingest-v2
	$(PY) eval/run_retrieval_eval.py --dataset v2

eval-retrieval-v2-tfidf: ingest-v2-tfidf
	EMBEDDING_BACKEND=tfidf $(PY) eval/run_retrieval_eval.py --dataset v2 --backend tfidf

# Both v2 backends, then restore the v1 semantic store.
eval-v2-all: eval-v2 eval-retrieval-v2-tfidf eval-retrieval-v2 ingest
	@echo "v2 done; documents table restored to v1 semantic (make ingest)"

# --- Dec 26, 2026 upgrade: the gate, its eval, and quality gates ---
test-pytest:
	$(PY) -m pytest tests/ -q

lint:
	.venv/bin/ruff check app/facts.py app/gate.py app/drafter.py app/pipeline.py eval/run_gate_eval.py tests/

security:
	.venv/bin/bandit -q app/facts.py app/gate.py app/drafter.py app/pipeline.py

gate-eval:
	$(PY) eval/run_gate_eval.py

pipeline-demo:
	$(PY) -m app.pipeline eval/pipeline_case_release.json --sign-off "W. Chase"
	$(PY) -m app.pipeline eval/pipeline_case_blocked.json
