#!/usr/bin/env python3
"""Ingest the synthetic corpus into Postgres/pgvector.

Loads eval/synthetic_corpus.jsonl (SYNTHETIC data only) into a
`documents` table with a pgvector `vector` column, using the
embedding backend selected by EMBEDDING_BACKEND (default: fastembed,
local BAAI/bge-small-en-v1.5 semantic model; `tfidf` selects the
TF-IDF comparison baseline). No external API is called and no
credential is used — both backends run fully locally.

Idempotent: drops and recreates the documents table on each run
(the vector dimension follows the active backend).
Run: .venv/bin/python -m app.ingest   (DATABASE_URL from .env)
Eval v2 corpus: .venv/bin/python -m app.ingest --dataset v2
(default v1; re-run without the flag to restore the v1 semantic store).
"""
import argparse

from dotenv import load_dotenv
from pgvector.psycopg import register_vector

from app.embeddings import CORPUS_PATH, build_model, doc_text, load_corpus
from app.retrieval import connect

CORPUS_V2_PATH = CORPUS_PATH.parent / "synthetic_corpus_v2.jsonl"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", choices=["v1", "v2"], default="v1",
                        help="v1 (default, 20 docs) or v2 (44 docs incl. distractors)")
    args = parser.parse_args()
    corpus_path = CORPUS_V2_PATH if args.dataset == "v2" else CORPUS_PATH
    load_dotenv()
    corpus = load_corpus(corpus_path)
    assert all(d.get("label") == "SYNTHETIC" for d in corpus), "synthetic data only"
    model = build_model(corpus_path=corpus_path)
    if model.backend == "tfidf":
        # TF-IDF path keeps doc_text() (title repeated = heading weight).
        texts = [doc_text(d) for d in corpus]
    else:
        # Semantic models get natural text: title once, then body.
        texts = [f"{d['title']}. {d['text']}" for d in corpus]
    if hasattr(model, "embed_documents"):
        embeddings = model.embed_documents(texts)
    else:
        embeddings = [model.embed_document(t) for t in texts]
    with connect() as conn:
        register_vector(conn)
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute("DROP TABLE IF EXISTS documents")
        conn.execute(
            f"""
            CREATE TABLE documents (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                label TEXT NOT NULL,
                text TEXT NOT NULL,
                embedding vector({model.dim}) NOT NULL
            )
            """
        )
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO documents (id, title, category, label, text, embedding) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                [
                    (d["id"], d["title"], d["category"], d["label"], d["text"], emb)
                    for d, emb in zip(corpus, embeddings)
                ],
            )
        count = conn.execute("SELECT count(*) FROM documents").fetchone()[0]
    print(f"Ingested {count} SYNTHETIC docs (dataset={args.dataset}) into documents table "
          f"(embedding dim={model.dim}, backend={model.backend}: {model.name}, "
          f"no external API)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
