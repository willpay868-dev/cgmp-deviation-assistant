#!/usr/bin/env python3
"""STEP 2 — RAGAS scoring of generated answers (bounded, honestly labeled).

Approved by Will Dec 22, 2026. Pipeline per v1 SYNTHETIC case:
  1. Retrieve top-3 context from pgvector (fastembed bge-small).
  2. Generate an answer with gemini-3.5-flash via the vault connector
     helper transport (app/gemini_transport.py). NO key exists in
     this project; the helper carries the vault credential.
  3. Score with ragas 0.4.4: faithfulness, answer_relevancy,
     context_precision — with the SAME helper transport wrapped as
     the judge LLM, and the local bge-small model wrapped as the
     RAGAS embeddings. All Gemini traffic goes through the helper.

Failure honesty: any case whose generation fails is EXCLUDED and
recorded with the reason. RAGAS runs with raise_exceptions=False, so
a failed judge call yields NaN for that metric/case — NaNs are
counted and reported as failed/excluded, NEVER replaced with a
default or passing score. Aggregates are computed over scored cases
only, and the actual n is printed everywhere.

These are SYNTHETIC-corpus, local-retrieval scores — NOT production
metrics.

Usage: .venv/bin/python eval/run_ragas.py [--limit N]
       .venv/bin/python eval/run_ragas.py --skip-generate --cases syn-004,syn-005,syn-006
Writes: eval/ragas_answers.json, eval/ragas_raw.json
"""
import argparse
import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv  # noqa: E402

from app import gemini_transport  # noqa: E402
from app.embeddings import build_model, load_corpus  # noqa: E402
from app.retrieval import connect, search  # noqa: E402

HERE = Path(__file__).parent

# Free-tier quota guard (learned Dec 22-23, 2026): the Gemini key is
# capped at 20 generate-content calls/day AND 5/minute. Parallel
# judge workers + RAGAS retries burn that budget and NaN the run, so
# judge calls are serialized and paced to one start every 13s
# (~4.6/minute, under the per-minute cap). See RunConfig below:
# max_workers=1, max_retries=1 (ragas passes max_retries to
# tenacity stop_after_attempt, so 1 = a single attempt, no retry).
JUDGE_MIN_INTERVAL_S = 13.0
_judge_lock = threading.Lock()
_judge_last_start = 0.0
_judge_call_count = 0


def _pace_judge_call() -> int:
    """Block until the next judge call may start; return its count."""
    global _judge_last_start, _judge_call_count
    with _judge_lock:
        wait = _judge_last_start + JUDGE_MIN_INTERVAL_S - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _judge_last_start = time.monotonic()
        _judge_call_count += 1
        return _judge_call_count

PROMPT_TEMPLATE = """You are a cGMP deviation investigation assistant. Answer ONLY from the retrieved context below. If the context does not cover something, say so. Cite the context document id(s) you used, like [doc-001].

Retrieved context:
{context}

Question: {question}

Answer with the investigation steps from the context, citing the document id."""


def generate_answers(cases, corpus, model, conn) -> list[dict]:
    records = []
    for case in cases:
        hits = search(conn, model, case["question"], k=3)
        contexts = [f"{corpus[h['id']]['title']}: {corpus[h['id']]['text']}" for h in hits]
        prompt = PROMPT_TEMPLATE.format(context="\n\n".join(
            f"[{h['id']}] {c}" for h, c in zip(hits, contexts)), question=case["question"])
        t0 = time.time()
        res = gemini_transport.generate(prompt)
        rec = {
            "case_id": case["id"],
            "question": case["question"],
            "retrieved_ids": [h["id"] for h in hits],
            "retrieved_contexts": contexts,
            "reference": "; ".join(case["expected_answer_points"]),
            "gen_status": res["status"],
            "gen_latency_s": res.get("latency_s") or round(time.time() - t0, 2),
            "answer": res.get("text"),
            "gen_note": res.get("note"),
        }
        records.append(rec)
        print(f"[gen] {case['id']}: {res['status']} ({rec['gen_latency_s']}s)", flush=True)
    return records


# --- RAGAS wrappers: ALL Gemini traffic through the helper transport ---

def build_ragas_wrappers(semantic_model):
    from langchain_core.embeddings import Embeddings
    from langchain_core.language_models.llms import LLM
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.llms import LangchainLLMWrapper

    class HelperLLM(LLM):
        """LangChain LLM whose every call shells out to the vault
        connector helper. Raises on helper failure so RAGAS records
        NaN for that judgment instead of inventing a score."""

        model_name: str = "gemini-3.5-flash"

        def _call(self, prompt, stop=None, run_manager=None, **kwargs):
            n = _pace_judge_call()
            print(f"[judge] call {n} starting (paced, serialized)", flush=True)
            res = gemini_transport.generate(prompt, model=self.model_name)
            if res["status"] != "ok":
                raise RuntimeError(f"gemini helper transport failed: {res.get('note')}")
            return res["text"]

        @property
        def _llm_type(self):
            return "gemini-vault-connector-helper"

    class LocalEmbeddings(Embeddings):
        """RAGAS embeddings = the project's local fastembed model."""

        def embed_documents(self, texts):
            return semantic_model.embed_documents(list(texts))

        def embed_query(self, text):
            return semantic_model.embed_query(text)

    return (LangchainLLMWrapper(HelperLLM()),
            LangchainEmbeddingsWrapper(LocalEmbeddings()))


def select_cases(records, case_ids):
    """Select saved generation records by case_id, preserving file order.

    Returns (selected, excluded): excluded holds (case_id, reason) for
    every requested ID not found in the answers file. Records whose
    generation failed ARE returned in selected — the caller's existing
    gen_status/answer filter excludes them with a printed [gen-failed]
    reason, exactly as in the --limit path. Nothing is substituted.
    """
    known = {r["case_id"] for r in records}
    wanted = set()
    excluded = []
    for cid in case_ids:
        if cid in known:
            wanted.add(cid)
        else:
            excluded.append((cid, "case ID not found in ragas_answers.json"))
    selected = [r for r in records if r["case_id"] in wanted]
    return selected, excluded


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--skip-generate", action="store_true",
                        help="reuse eval/ragas_answers.json if present")
    parser.add_argument("--cases", type=str, default=None,
                        help="comma-separated case IDs to select from the saved "
                             "answers file (with --skip-generate); overrides --limit slicing")
    args = parser.parse_args()
    load_dotenv()

    qa = [json.loads(l) for l in (HERE / "synthetic_qa.jsonl").read_text().splitlines() if l.strip()]
    qa = qa[: args.limit]
    assert all(c.get("label") == "SYNTHETIC" for c in qa)
    corpus = {d["id"]: d for d in load_corpus(HERE / "synthetic_corpus.jsonl")}
    model = build_model()

    answers_path = HERE / "ragas_answers.json"
    if args.skip_generate and answers_path.exists():
        saved = json.loads(answers_path.read_text())
        if args.cases:
            wanted = [c.strip() for c in args.cases.split(",") if c.strip()]
            records, excluded = select_cases(saved, wanted)
            for cid, reason in excluded:
                print(f"[cases] excluded {cid}: {reason}", flush=True)
            print(f"reusing {len(records)} saved generation records "
                  f"selected by --cases {','.join(wanted)}")
        else:
            records = saved[: args.limit]
            print(f"reusing {len(records)} saved generation records (limit={args.limit})")
    else:
        with connect() as conn:
            records = generate_answers(qa, corpus, model, conn)
        answers_path.write_text(json.dumps(records, indent=2))

    scored = [r for r in records if r["gen_status"] == "ok" and r["answer"]]
    failed_gen = [r for r in records if r not in scored]
    for r in failed_gen:
        print(f"[gen-failed] {r['case_id']}: {r.get('gen_note')}", flush=True)
    if not scored:
        print("No successfully generated answers — nothing to score.")
        return 1

    from datasets import Dataset
    from ragas import evaluate
    from ragas.metrics import answer_relevancy, context_precision, faithfulness
    from ragas.run_config import RunConfig

    dataset = Dataset.from_dict({
        "user_input": [r["question"] for r in scored],
        "response": [r["answer"] for r in scored],
        "retrieved_contexts": [r["retrieved_contexts"] for r in scored],
        "reference": [r["reference"] for r in scored],
    })
    llm, embeddings = build_ragas_wrappers(model)
    result = evaluate(
        dataset=dataset,
        metrics=[faithfulness, answer_relevancy, context_precision],
        llm=llm,
        embeddings=embeddings,
        # Serialized + single-attempt: free-tier caps are 20/day and
        # 5/minute; parallelism/retries only burn quota (see top).
        run_config=RunConfig(max_workers=1, max_retries=1),
        raise_exceptions=False,
    )
    df = result.to_pandas()
    metric_cols = [c for c in ("faithfulness", "answer_relevancy", "context_precision")
                   if c in df.columns]
    per_case = []
    for rec, (_, row) in zip(scored, df.iterrows()):
        entry = {"case_id": rec["case_id"]}
        for col in metric_cols:
            val = row[col]
            entry[col] = None if val != val else round(float(val), 4)  # NaN -> None (failed)
        per_case.append(entry)

    aggregates = {}
    for col in metric_cols:
        vals = [e[col] for e in per_case if e[col] is not None]
        aggregates[col] = {
            "mean_over_scored": round(sum(vals) / len(vals), 4) if vals else None,
            "n_scored": len(vals),
            "n_failed_nan": len(per_case) - len(vals),
        }
    out = {
        "label": "SYNTHETIC corpus, local retrieval — NOT production metrics",
        "judge_and_generation_model": "gemini-3.5-flash via custom.google-gemini vault connector helper",
        "embeddings": "fastembed BAAI/bge-small-en-v1.5 (local)",
        "ragas_version": "0.4.4",
        "judge_call_count": _judge_call_count,
        "judge_pacing": "serialized, one call start per 13s, single attempt (max_workers=1, max_retries=1); a 503 retry inside the transport would be an extra physical call not in judge_call_count",
        "n_cases_attempted": len(records),
        "n_generation_ok": len(scored),
        "generation_failures": [{"case_id": r["case_id"], "note": r.get("gen_note")}
                                for r in failed_gen],
        "aggregates": aggregates,
        "per_case": per_case,
    }
    (HERE / "ragas_raw.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(aggregates, indent=2))
    print(f"n attempted={len(records)} generation_ok={len(scored)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
