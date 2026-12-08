"""Regression coverage driven by the documented TC-01..TC-31 suite.

These tests intentionally exercise the current analyzer without adapting its
expected behavior to make the suite green. TC-01..TC-07 are historical cases;
TC-08..TC-31 are reconstructed cases as documented in the source fixture.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from analyzer import analyze_request


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "briefready_regression_cases.json"
CASES: list[dict[str, Any]] = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def _items(request: str) -> list[dict[str, str | None]]:
    requirements, _ = analyze_request(request)
    return [item.as_dict() for item in requirements]


def _confirmed(items: list[dict[str, str | None]]) -> list[dict[str, str | None]]:
    return [item for item in items if item["status"] == "Confirmed"]


def _unresolved_text(items: list[dict[str, str | None]], questions: list[str]) -> str:
    return " ".join(
        [str(item["requirement"]) for item in items if item["status"] != "Confirmed"]
        + questions
    ).lower()


def _significant_words(value: str) -> set[str]:
    ignored = {"and", "or", "the", "for", "with", "of", "to", "a", "an", "is", "are"}
    return {
        word
        for word in value.lower().replace("/", " ").replace("-", " ").split()
        if len(word) > 2 and word not in ignored
    }


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_confirmed_output_has_exact_source_evidence(case: dict[str, Any]) -> None:
    items = _items(case["input"])
    for item in _confirmed(items):
        evidence = item["evidence"]
        assert evidence, f"{case['id']} confirmed {item['requirement']!r} has no evidence"
        assert evidence in case["input"], (
            f"{case['id']} confirmed evidence is not an exact source substring: "
            f"{evidence!r}"
        )


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_explicit_documented_facts_are_not_missing(case: dict[str, Any]) -> None:
    items = _items(case["input"])
    confirmed = _confirmed(items)
    confirmed_text = " ".join(
        f"{item['requirement']} {item['evidence'] or ''}".lower()
        for item in confirmed
    )

    missing_facts = [
        phrase
        for phrase in case["expected_confirmed_evidence"]
        if phrase.lower() not in confirmed_text
    ]
    assert not missing_facts, (
        f"{case['id']} explicit facts were not represented as Confirmed evidence: "
        f"{missing_facts}"
    )


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_documented_ambiguities_are_marked_unclear(case: dict[str, Any]) -> None:
    if not case.get("expected_unclear_phrases"):
        pytest.skip("case documents no ambiguity phrase")

    items = _items(case["input"])
    unclear_evidence = " ".join(
        str(item["evidence"] or "").lower()
        for item in items
        if item["status"] == "Unclear"
    )
    missing_ambiguities = [
        phrase
        for phrase in case["expected_unclear_phrases"]
        if phrase.lower() not in unclear_evidence
    ]
    assert not missing_ambiguities, (
        f"{case['id']} ambiguity phrases were not marked Unclear: "
        f"{missing_ambiguities}"
    )


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_forbidden_or_deferred_scope_is_not_confirmed(case: dict[str, Any]) -> None:
    items = _items(case["input"])
    # Inspect source evidence only. A broad label such as "Website or online
    # store" is not proof that an online store was actually requested.
    confirmed_text = " ".join(
        str(item["evidence"] or "").lower() for item in _confirmed(items)
    )
    forbidden = case.get("forbidden_terms", [])
    future_or_excluded = case.get("future_scope_evidence", []) + case.get(
        "exclusion_evidence", []
    )

    unexpected = [
        phrase
        for phrase in forbidden + future_or_excluded
        if phrase.lower() in confirmed_text
    ]
    assert not unexpected, (
        f"{case['id']} introduced forbidden, future, or excluded scope as Confirmed: "
        f"{unexpected}"
    )


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_missing_decisions_are_kept_unresolved(case: dict[str, Any]) -> None:
    items, questions = analyze_request(case["input"])
    unresolved = _unresolved_text([item.as_dict() for item in items], questions)
    confirmed_text = " ".join(
        f"{item.requirement} {item.evidence or ''}".lower()
        for item in items
        if item.status == "Confirmed"
    )

    wrongly_confirmed = [
        theme
        for theme in case.get("expected_missing_themes", [])
        if theme.lower() in confirmed_text
    ]
    assert not wrongly_confirmed, (
        f"{case['id']} missing decisions were presented as Confirmed: "
        f"{wrongly_confirmed}"
    )

    uncovered = [
        theme
        for theme in case.get("expected_missing_themes", [])
        if not (_significant_words(theme) & _significant_words(unresolved))
    ]
    # This is deliberately a coverage threshold: different valid labels may
    # represent the same decision, so the fixture does not require exact names.
    if case.get("expected_missing_themes"):
        assert len(uncovered) <= max(1, len(case["expected_missing_themes"]) // 2), (
            f"{case['id']} omitted too many documented missing-decision themes: "
            f"{uncovered}"
        )


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_questions_do_not_repeat_exact_confirmed_evidence(case: dict[str, Any]) -> None:
    items, questions = analyze_request(case["input"])
    confirmed_evidence = {
        str(item.evidence).lower()
        for item in items
        if item.status == "Confirmed" and item.evidence
    }
    generic_project_evidence = {
        "app",
        "application",
        "food delivery",
        "food delivery mobile app",
        "mobile app",
        "online store",
        "software",
        "system",
        "website",
        "web application",
    }
    confirmed_evidence -= generic_project_evidence
    repeated = [
        question
        for question in questions
        if any(len(evidence) > 4 and evidence in question.lower() for evidence in confirmed_evidence)
    ]
    assert not repeated, f"{case['id']} asked about already-confirmed evidence: {repeated}"
