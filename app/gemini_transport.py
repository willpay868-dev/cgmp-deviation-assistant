"""Gemini transport — live generation via the Secure Vault connector helper.

Will's Gemini API key lives ONLY in the Secure Vault, registered
with the `custom.google-gemini` connector. The vault never returns
the raw key, so this project NEVER holds a key: no key in any file,
env var, command argument, or log.

The approved transport is the connector helper:

    python3 ~/workspace/custom-connectors/custom.google-gemini/bin/gemini_api.py \
        generate --model <model> --prompt "..."

The helper posts to generativelanguage.googleapis.com and the
runtime swaps in the real credential on approved requests to that
registered host. See:
  ~/workspace/custom-connectors/custom.google-gemini/CONNECTOR.md

Error handling follows that doc:
- 503 (high demand): wait ~25s, retry the same request ONCE.
- 404 (model retired for new users): report; pick a model from
  list-models — never improvise a substitute inside this module.
- 401/403: report (request did not carry a valid credential);
  do not improvise.

If the helper is missing or the call fails, callers get a structured
error dict — generation fails CLOSED, never fabricates an answer.
"""
import os
import subprocess
import time
from pathlib import Path

HELPER = Path.home() / "workspace/custom-connectors/custom.google-gemini/bin/gemini_api.py"
DEFAULT_MODEL = "gemini-3.5-flash"
RETRY_WAIT_S = 25


def helper_available() -> bool:
    return HELPER.is_file()


def model_name() -> str:
    return os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL


def list_models(timeout: int = 60) -> dict:
    """Harmless read: list the models the vault-held key can call."""
    if not helper_available():
        return {"status": "unavailable", "models": [], "note": f"helper not found at {HELPER}"}
    proc = subprocess.run(
        ["python3", str(HELPER), "list-models"],
        capture_output=True, text=True, timeout=timeout,
    )
    if proc.returncode != 0:
        return {"status": "error", "models": [],
                "note": f"list-models failed (rc={proc.returncode}): {proc.stderr.strip()[:500]}"}
    models = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    return {"status": "ok", "models": models, "count": len(models)}


def _one_call(prompt: str, model: str, timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["python3", str(HELPER), "generate", "--model", model, "--prompt", prompt],
        capture_output=True, text=True, timeout=timeout,
    )


def generate(prompt: str, model: str | None = None, timeout: int = 180) -> dict:
    """One live generation via the vault connector helper.

    Returns {"status": "ok", "model", "text", "latency_s", "retried_503"}
    or {"status": "error"/"unavailable", ...} — never raises for API
    failures, and never fabricates text.
    """
    model = model or model_name()
    if not helper_available():
        return {"status": "unavailable", "model": model, "text": None,
                "note": f"connector helper not found at {HELPER}"}
    start = time.time()
    retried = False
    try:
        proc = _one_call(prompt, model, timeout)
        if proc.returncode != 0 and "503" in (proc.stderr or ""):
            # Per connector doc: high demand — wait ~25s, retry once.
            time.sleep(RETRY_WAIT_S)
            retried = True
            proc = _one_call(prompt, model, timeout)
    except subprocess.TimeoutExpired:
        return {"status": "error", "model": model, "text": None,
                "latency_s": round(time.time() - start, 2), "retried_503": retried,
                "note": f"helper call timed out after {timeout}s"}
    latency = round(time.time() - start, 2)
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()[:800]
        return {"status": "error", "model": model, "text": None,
                "latency_s": latency, "retried_503": retried,
                "note": f"helper generate failed (rc={proc.returncode}): {err}"}
    return {"status": "ok", "model": model, "text": proc.stdout.strip(),
            "latency_s": latency, "retried_503": retried}
