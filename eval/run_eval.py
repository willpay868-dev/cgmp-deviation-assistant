#!/usr/bin/env python3
"""Eval dataset validator — synthetic corpus + labeled Q&A.

No model calls, no RAGAS scoring yet: there is no retrieval/generation
system to score. This validates the dataset the future eval will run
against: every case is SYNTHETIC, ids are unique, and every expected
reference exists in the corpus, so retrieval hit-rate is computable
the day retrieval lands. When scoring exists, wire RAGAS metrics in
here and print the raw scores — no overrides, no forced passes.

Dataset: v1 (default, 20 docs / 20 cases, Dec 22, 2026 baseline) or
v2 (`--dataset v2`: 44 docs incl. 24 near-neighbor distractors /
36 paraphrased cases). v1 files are never modified by v2 work.
"""
import argparse
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent

DATASETS = {
    "v1": ("synthetic_corpus.jsonl", "synthetic_qa.jsonl"),
    "v2": ("synthetic_corpus_v2.jsonl", "synthetic_qa_v2.jsonl"),
}


def load(name):
    return [json.loads(line) for line in (HERE / name).read_text().splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", choices=["v1", "v2"], default="v1")
    args = parser.parse_args()
    corpus_name, qa_name = DATASETS[args.dataset]
    corpus = load(corpus_name)
    qa = load(qa_name)
    assert all(r.get("label") == "SYNTHETIC" for r in corpus + qa), "dataset must be synthetic only"
    corpus_ids = [r["id"] for r in corpus]
    qa_ids = [r["id"] for r in qa]
    assert len(set(corpus_ids)) == len(corpus_ids), "duplicate corpus ids"
    assert len(set(qa_ids)) == len(qa_ids), "duplicate qa ids"
    for r in qa:
        refs = r.get("expected_reference_ids") or []
        assert refs, f"{r['id']}: no expected_reference_ids"
        for ref in refs:
            assert ref in corpus_ids, f"{r['id']}: reference {ref} not in corpus"
        assert r.get("expected_answer_points"), f"{r['id']}: no expected answer points"
    if args.dataset == "v2":
        # v2 must keep the original 20 docs verbatim as its first 20.
        v1_corpus = load(DATASETS["v1"][0])
        assert corpus[: len(v1_corpus)] == v1_corpus, "v2 corpus must start with v1 docs verbatim"
    cats = Counter(r["category"] for r in corpus)
    print(f"Dataset: {args.dataset}")
    print(f"Corpus: {len(corpus)} SYNTHETIC reference docs, categories: {dict(sorted(cats.items()))}")
    print(f"Eval cases: {len(qa)} SYNTHETIC labeled Q&A, all references resolve to corpus docs")
    print("Dataset validation only — retrieval hit-rate lives in eval/run_retrieval_eval.py")
    print("(pgvector; default embeddings = local semantic fastembed/BAAI bge-small-en-v1.5, "
          "TF-IDF stand-in kept as comparison baseline; RAGAS attempted Dec 22, 2026 — judging blocked by the Gemini free-tier daily quota, no scores measured; see eval/ragas_results.md).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
