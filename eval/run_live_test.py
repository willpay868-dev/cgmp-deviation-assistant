#!/usr/bin/env python3
"""STEP 1 — ONE live RAG generation test via the vault connector helper.

Approved by Will Dec 22, 2026. Takes ONE synthetic v1 eval case,
retrieves context from pgvector (fastembed bge-small semantic
backend, v1 store), builds a grounded RAG prompt, and calls
gemini-3.5-flash through the custom.google-gemini connector helper
(app/gemini_transport.py — the Secure Vault holds the key; no key
exists in this project).

Records to eval/live_test_result.md: latency, the answer text, the
retrieved doc ids, and automated grounding checks (expected doc
cited? expected doc in retrieved set?). A human reads the answer
before any quality claim is made — the script does not grade prose.

On 503 the transport waits ~25s and retries once (connector doc).
SYNTHETIC data only.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv  # noqa: E402

from app import gemini_transport  # noqa: E402
from app.embeddings import build_model, load_corpus  # noqa: E402
from app.retrieval import connect, search  # noqa: E402

HERE = Path(__file__).parent
CASE_ID = sys.argv[1] if len(sys.argv) > 1 else "syn-001"

PROMPT_TEMPLATE = """You are a cGMP deviation investigation assistant. Answer ONLY from the retrieved context below. If the context does not cover something, say so. Cite the context document id(s) you used, like [doc-001].

Retrieved context:
{context}

Question: {question}

Answer with the investigation steps from the context, citing the document id."""


def main() -> int:
    load_dotenv()
    qa = [json.loads(l) for l in (HERE / "synthetic_qa.jsonl").read_text().splitlines() if l.strip()]
    corpus = {d["id"]: d for d in load_corpus(HERE / "synthetic_corpus.jsonl")}
    case = next(c for c in qa if c["id"] == CASE_ID)
    assert case.get("label") == "SYNTHETIC"

    models = gemini_transport.list_models()
    listed = any(m.endswith("/" + gemini_transport.model_name()) or
                 m == gemini_transport.model_name() for m in models.get("models", []))
    print(f"list-models: status={models['status']} count={models.get('count')} "
          f"{gemini_transport.model_name()} listed={listed}")

    model = build_model()  # fastembed default
    with connect() as conn:
        hits = search(conn, model, case["question"], k=3)
    hit_ids = [h["id"] for h in hits]
    context = "\n\n".join(
        f"[{h['id']}] {corpus[h['id']]['title']}: {corpus[h['id']]['text']}" for h in hits
    )
    prompt = PROMPT_TEMPLATE.format(context=context, question=case["question"])

    t0 = time.time()
    result = gemini_transport.generate(prompt)
    wall = round(time.time() - t0, 2)
    print(f"generate: status={result['status']} latency={result.get('latency_s')}s wall={wall}s "
          f"retried_503={result.get('retried_503')}")
    if result["status"] != "ok":
        print(f"FAILED: {result.get('note')}")
        return 1

    answer = result["text"]
    expected_ids = case["expected_reference_ids"]
    cited = [eid for eid in expected_ids if eid in answer]
    out = {
        "case_id": case["id"],
        "question": case["question"],
        "model": result["model"],
        "latency_s": result["latency_s"],
        "retried_503": result["retried_503"],
        "retrieved_ids": hit_ids,
        "expected_reference_ids": expected_ids,
        "expected_doc_retrieved": all(e in hit_ids for e in expected_ids),
        "expected_doc_cited_in_answer": cited,
        "answer": answer,
        "expected_answer_points": case["expected_answer_points"],
    }
    (HERE / "live_test_raw.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: v for k, v in out.items() if k != "answer"}, indent=2))
    print("--- ANSWER ---")
    print(answer)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
