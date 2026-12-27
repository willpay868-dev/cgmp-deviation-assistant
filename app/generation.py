"""Generation path — Gemini via the Secure Vault connector helper, FAIL-CLOSED.

Will's pick (Dec 22, 2026): generation model = gemini-3.5-flash,
read from the GEMINI_MODEL env var. It is the only model with a
successful test call on record for his Gemini key (Dec 14, 2026,
~3.5s, in another lane).

KEY ARCHITECTURE (changed Dec 22, 2026): Will's Gemini key lives
ONLY in the Secure Vault via the `custom.google-gemini` connector.
The vault never returns the raw key, so this project never holds
one — no key in any file, env var, or log. Live generation therefore
goes through app/gemini_transport.py, which subprocess-calls the
connector helper (the runtime swaps in the real credential on
approved requests to generativelanguage.googleapis.com). The earlier
langchain-google-genai path needed a raw key in the environment and
can never be used under this architecture; it has been removed.

Fail-closed contract: if the connector helper is unavailable, or a
live call errors, generate_answer() returns a stub/error dict and
NEVER fabricates an answer.
"""
import os

from app import gemini_transport


def generation_config() -> dict:
    """Report the effective generation config. No key exists to expose:
    the credential is held by the vault connector, never by this project."""
    return {
        "model": os.environ.get("GEMINI_MODEL") or gemini_transport.DEFAULT_MODEL,
        "transport": "custom.google-gemini connector helper (Secure Vault credential)",
        "helper_available": gemini_transport.helper_available(),
        "api_key_in_project": False,
    }


def generate_answer(prompt: str) -> dict:
    """Generate an answer via the vault connector helper, or fail closed.

    Returns {"status": "ok", "answer": ..., "latency_s": ...} on a
    live success; {"status": "stub"/"error", "answer": None, ...}
    otherwise — with NO fabricated text in either failure case.
    """
    if not gemini_transport.helper_available():
        return {
            "status": "stub",
            "model": os.environ.get("GEMINI_MODEL") or gemini_transport.DEFAULT_MODEL,
            "answer": None,
            "note": ("STUB (fail-closed): the custom.google-gemini connector helper "
                     "is unavailable, so no live call can be made. Will's Gemini "
                     "key lives in the Secure Vault only and is never placed in "
                     "this project."),
        }
    result = gemini_transport.generate(prompt)
    if result["status"] != "ok":
        return {
            "status": "error",
            "model": result["model"],
            "answer": None,
            "latency_s": result.get("latency_s"),
            "note": f"Live generation failed and no answer was fabricated: {result.get('note')}",
        }
    return {
        "status": "ok",
        "model": result["model"],
        "answer": result["text"],
        "latency_s": result["latency_s"],
        "retried_503": result["retried_503"],
        "note": "live call via custom.google-gemini connector helper (vault credential)",
    }


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    print(generation_config())
