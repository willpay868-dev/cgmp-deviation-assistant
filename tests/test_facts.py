"""Tests for the deterministic fact extractor (app/facts.py)."""
from app.facts import extract_facts


def test_extracts_all_fact_types():
    text = (
        "Autoclave AC-101, batch B-1042: peaked at 118.4 °C at 02:31, "
        "aborted at 02:40 after 16 minutes."
    )
    facts = extract_facts(text)
    assert ("equipment", "AC-101") in facts
    assert ("batch", "B-1042") in facts
    assert ("temp_c", 118.4) in facts
    assert ("time", "02:31") in facts
    assert ("time", "02:40") in facts
    assert ("duration_min", 16.0) in facts


def test_negative_temperature():
    facts = extract_facts("Shelf temperature peaked at -18.5 °C.")
    assert ("temp_c", -18.5) in facts


def test_hours_convert_to_minutes():
    facts = extract_facts("The excursion lasted 1.5 hours.")
    assert ("duration_min", 90.0) in facts


def test_no_facts_in_plain_narrative():
    assert extract_facts("The excursion was caused by a steam supply failure.") == set()
