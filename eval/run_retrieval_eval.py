#!/usr/bin/env python3
"""Retrieval hit-rate eval over pgvector — backend-aware.

For each labeled SYNTHETIC Q&A case, embeds the question
with the selected embedding backend, queries Postgres/pgvector by
cosine distance (<=>), and checks whether the case's mapped target
doc appears in the top-k.

Dataset: v1 (default, 20 docs / 20 cases) or v2 (`--dataset v2`:
44 docs incl. 24 near-neighbor distractors / 36 paraphrased cases).
The documents table must hold the SAME dataset + backend
(`make ingest` / `make ingest-v2`, TF-IDF variants likewise).

Backend selection: EMBEDDING_BACKEND env var or --backend flag.
  - fastembed (default): local semantic model BAAI/bge-small-en-v1.5
    via fastembed (ONNX, 384-dim) — Will's pick Dec 22, 2026.
  - tfidf: deterministic local TF-IDF stand-in (comparison baseline).

The documents table must have been ingested with the SAME backend
(dimensions differ); pgvector errors on a mismatch instead of
silently returning wrong results.

HONEST LABEL: hit rates printed here are ACTUAL measured numbers for
the named backend against the synthetic corpus. They are NOT
production RAGAS scores. No overrides, no forced passes — the
scoring below is a plain membership check on the raw top-k ids,
and the raw counts are printed.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv  # noqa: E402

from app.embeddings import build_model, load_corpus  # noqa: E402
from app.retrieval import connect, search  # noqa: E402

HERE = Path(__file__).parent

DATASETS = {
    "v1": ("synthetic_corpus.jsonl", "synthetic_qa.jsonl"),
    "v2": ("synthetic_corpus_v2.jsonl", "synthetic_qa_v2.jsonl"),
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", default=None,
                        help="fastembed (default) or tfidf; overrides EMBEDDING_BACKEND")
    parser.add_argument("--dataset", choices=["v1", "v2"], default="v1")
    args = parser.parse_args()
    load_dotenv()
    corpus_name, qa_name = DATASETS[args.dataset]
    qa = [json.loads(l) for l in (HERE / qa_name).read_text().splitlines() if l.strip()]
    corpus_path = HERE / corpus_name
    corpus_ids = {d["id"] for d in load_corpus(corpus_path)}
    model = build_model(args.backend, corpus_path=corpus_path)
    hits1 = hits3 = 0
    with connect() as conn:
        for case in qa:
            targets = set(case.get("expected_reference_ids") or [])
            assert targets and targets <= corpus_ids, f"{case['id']}: bad targets"
            top3 = [h["id"] for h in search(conn, model, case["question"], k=3)]
            if top3 and top3[0] in targets:
                hits1 += 1
            if targets & set(top3):
                hits3 += 1
            print(f"{case['id']}: top3={top3} target={sorted(targets)}")
    n = len(qa)
    print()
    print(f"Dataset: {args.dataset} ({len(corpus_ids)} SYNTHETIC docs in corpus file)")
    print(f"Cases: {n} SYNTHETIC labeled Q&A")
    print(f"Hit-rate@1: {hits1}/{n} = {hits1 / n:.3f}")
    print(f"Hit-rate@3: {hits3}/{n} = {hits3 / n:.3f}")
    print(f"Embedding backend: {model.name} (dim={model.dim}) — "
          "measured locally on the synthetic corpus; NOT RAGAS/production metrics.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
