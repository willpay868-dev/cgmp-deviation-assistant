"""Deterministic fact extraction — the gate's only "reading" mechanism.

The gate never uses an LLM. It extracts typed facts from text with
fixed regular expressions and compares them as normalized values:

- temperatures  -> ("temp_c", float)          e.g. "118.4 °C"
- clock times   -> ("time", "HH:MM")          e.g. "02:40"
- durations     -> ("duration_min", float)    e.g. "16 minutes", "1.5 hours"
- equipment ids -> ("equipment", "AC-101")    e.g. "AC-101", "LYO-204"
- batch/lot ids -> ("batch", "B-1042")        e.g. "B-1042", "LOT-88A41"

Same extractor runs on claim text and on evidence text, so a claim is
supported exactly when every fact it asserts is found in the evidence
it cites. No embeddings, no fuzzy matching, no model judgment.
"""
import re

TEMP_RE = re.compile(r"(-?\d+(?:\.\d+)?)\s*°\s*C\b")
TIME_RE = re.compile(r"\b([01]\d|2[0-3]):([0-5]\d)\b")
DURATION_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(minutes?|mins?|hours?|hrs?)\b", re.IGNORECASE)
EQUIPMENT_RE = re.compile(r"\b(?:AC|LYO|CR|FRZ|OVN|STM)-\d{2,4}\b")
BATCH_RE = re.compile(r"\bB-\d{3,6}\b|\bLOT-[A-Z0-9]{3,}\b")


def extract_facts(text: str) -> set[tuple[str, object]]:
    """Return the set of typed facts asserted anywhere in ``text``."""
    facts: set[tuple[str, object]] = set()
    for m in TEMP_RE.finditer(text):
        facts.add(("temp_c", round(float(m.group(1)), 2)))
    for m in TIME_RE.finditer(text):
        facts.add(("time", f"{m.group(1)}:{m.group(2)}"))
    for m in DURATION_RE.finditer(text):
        value = float(m.group(1))
        if m.group(2).lower().startswith("h"):
            value *= 60.0
        facts.add(("duration_min", round(value, 2)))
    for m in EQUIPMENT_RE.finditer(text):
        facts.add(("equipment", m.group(0)))
    for m in BATCH_RE.finditer(text):
        facts.add(("batch", m.group(0)))
    return facts


def format_fact(fact: tuple[str, object]) -> str:
    """Human-readable rendering of one typed fact, for block reports."""
    kind, value = fact
    if kind == "temp_c":
        return f"temperature {value} °C"
    if kind == "time":
        return f"time {value}"
    if kind == "duration_min":
        return f"duration {value} minutes"
    if kind == "equipment":
        return f"equipment {value}"
    if kind == "batch":
        return f"batch {value}"
    return f"{kind} {value}"
