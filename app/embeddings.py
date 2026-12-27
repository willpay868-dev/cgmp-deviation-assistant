"""Embedding backends for the cGMP Deviation Assistant.

Two backends, selected by the EMBEDDING_BACKEND env var:

- ``fastembed`` (DEFAULT, Will's pick Dec 22, 2026 — local free
  embeddings): BAAI/bge-small-en-v1.5 served locally by fastembed
  (ONNX, 384-dim). Real semantic model embeddings, computed entirely
  on this machine. The model weights are a public download from
  HuggingFace — no account, no token, no API call, no credential.
- ``tfidf`` (comparison baseline): the deterministic TF-IDF stand-in
  this project started with (corpus-built vocabulary, dim = vocab
  size). Kept so the metrics table can compare the two approaches
  honestly. NOT semantic embeddings.

Honest labeling rule: every eval number must name the backend that
produced it. Neither backend's numbers are production RAGAS scores.
"""
import json
import math
import os
import re
from collections import Counter
from pathlib import Path

TOKEN_RE = re.compile(r"[a-z0-9]+")

STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "with",
    "is", "are", "was", "were", "be", "been", "it", "its", "this", "that",
    "what", "how", "should", "during", "when", "after", "before", "into",
    "fictional", "synthetic", "only", "example",
}

CORPUS_PATH = Path(__file__).resolve().parent.parent / "eval" / "synthetic_corpus.jsonl"

DEFAULT_BACKEND = "fastembed"
FASTEMBED_MODEL_NAME = "BAAI/bge-small-en-v1.5"
FASTEMBED_DIM = 384


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS and len(t) > 1]


def load_corpus(path: Path = CORPUS_PATH) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def doc_text(doc: dict) -> str:
    # Title repeated to give heading terms extra weight (TF-IDF backend).
    return f"{doc['title']} {doc['title']} {doc['text']}"


class TfidfModel:
    """Vocabulary + IDF built deterministically from the corpus.

    Comparison baseline only — keyword vectors, not semantic embeddings.
    """

    name = "local TF-IDF stand-in (app/embeddings.py TfidfModel)"
    backend = "tfidf"

    def __init__(self, corpus: list[dict]):
        df: Counter[str] = Counter()
        for doc in corpus:
            df.update(set(tokenize(doc_text(doc))))
        self.vocab: list[str] = sorted(df)
        self.index = {t: i for i, t in enumerate(self.vocab)}
        n = len(corpus)
        self.idf = {t: math.log((1 + n) / (1 + df[t])) + 1.0 for t in self.vocab}

    @property
    def dim(self) -> int:
        return len(self.vocab)

    def embed(self, text: str) -> list[float]:
        counts = Counter(t for t in tokenize(text) if t in self.index)
        vec = [0.0] * self.dim
        for term, c in counts.items():
            tf = 1.0 + math.log(c)
            vec[self.index[term]] = tf * self.idf[term]
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec

    # Uniform interface with SemanticModel: TF-IDF has no query/passage
    # asymmetry, so both delegate to embed().
    def embed_document(self, text: str) -> list[float]:
        return self.embed(text)

    def embed_query(self, text: str) -> list[float]:
        return self.embed(text)


class SemanticModel:
    """Local semantic embeddings via fastembed (ONNX, runs on CPU).

    Model: BAAI/bge-small-en-v1.5 (384-dim, L2-normalized output).
    bge models are asymmetric-retrieval models: passages use embed(),
    queries use query_embed() (which applies the model's query prefix).
    Weights are cached under the fastembed cache dir after the first
    public, token-free download.
    """

    name = f"fastembed {FASTEMBED_MODEL_NAME} (local ONNX semantic model)"
    backend = "fastembed"

    def __init__(self, model_name: str = FASTEMBED_MODEL_NAME):
        from fastembed import TextEmbedding  # lazy: TF-IDF path stays light

        self.model_name = model_name
        # Persistent project-local cache (fastembed's default /tmp cache
        # is wiped on VM restart; the model is a public download either
        # way and re-fetches automatically on first use).
        cache_dir = os.environ.get(
            "FASTEMBED_CACHE_DIR",
            str(Path(__file__).resolve().parent.parent / ".model-cache"),
        )
        self._model = TextEmbedding(model_name=model_name, cache_dir=cache_dir)

    @property
    def dim(self) -> int:
        return FASTEMBED_DIM

    def embed(self, text: str) -> list[float]:
        return self.embed_document(text)

    def embed_document(self, text: str) -> list[float]:
        vec = next(iter(self._model.embed([text])))
        return [float(x) for x in vec]

    def embed_query(self, text: str) -> list[float]:
        vec = next(iter(self._model.query_embed([text])))
        return [float(x) for x in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[float(x) for x in v] for v in self._model.embed(list(texts))]


def build_tfidf_model(corpus_path: Path = CORPUS_PATH) -> TfidfModel:
    # TF-IDF vocabulary/IDF must come from the SAME corpus that was
    # ingested (v1 default; eval v2 passes its corpus explicitly).
    return TfidfModel(load_corpus(corpus_path))


def build_model(backend: str | None = None, corpus_path: Path = CORPUS_PATH):
    """Build the embedding model for `backend` (default: env or fastembed)."""
    backend = (backend or os.environ.get("EMBEDDING_BACKEND") or DEFAULT_BACKEND).lower()
    if backend == "fastembed":
        return SemanticModel()
    if backend == "tfidf":
        return build_tfidf_model(corpus_path)
    raise ValueError(f"Unknown EMBEDDING_BACKEND: {backend!r} (use 'fastembed' or 'tfidf')")


def get_embedding_model(backend: str | None = None, corpus_path: Path = CORPUS_PATH):
    return build_model(backend, corpus_path=corpus_path)
