"""pgvector retrieval path — top-k documents by cosine distance (<=>).

Works with either embedding backend from app/embeddings.py (selected
by EMBEDDING_BACKEND, default fastembed = local BAAI/bge-small-en-v1.5
semantic model). The documents table must have been ingested with the
SAME backend — vector dimensions differ (384 semantic vs corpus-vocab
TF-IDF), and pgvector will error on a mismatch rather than guess.
"""
import os

import psycopg
from pgvector.psycopg import register_vector

from app.embeddings import build_model


def connect():
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL not set (copy .env.example to .env locally)")
    conn = psycopg.connect(url)
    register_vector(conn)
    return conn


def search(conn, model, query: str, k: int = 3) -> list[dict]:
    """Return top-k docs ordered by cosine distance to the query."""
    vec = model.embed_query(query)
    rows = conn.execute(
        """
        SELECT id, title, category, embedding <=> %s::vector AS distance
        FROM documents
        ORDER BY embedding <=> %s::vector
        LIMIT %s
        """,
        (vec, vec, k),
    ).fetchall()
    return [
        {"id": r[0], "title": r[1], "category": r[2], "distance": float(r[3])}
        for r in rows
    ]


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    model = build_model()
    q = "autoclave cycle aborted before sterilization hold time"
    with connect() as conn:
        for hit in search(conn, model, q, k=3):
            print(f"{hit['id']}  dist={hit['distance']:.4f}  {hit['title']}")
