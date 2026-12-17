
import json
from pathlib import Path
from collections import Counter
from typing import Any

from analyzer import analyze_request


FIXTURE_PATH = (
    Path(__file__).parent
    / "tests"
    / "fixtures"
    / "briefready_regression_cases.json"
)


def significant_words(value: str) -> set[str]:
    ignored = {
        "and", "or", "the", "for", "with",
        "of", "to", "a", "an", "is", "are"
    }

    words = (
        value.lower()
        .replace("/", " ")
        .replace("-", " ")
        .split()
    )

    return {
        word for word in words
        if len(word) > 2 and word not in ignored
    }


def evaluate_case(case: dict[str, Any]) -> dict[str, Any]:
    requirements, questions = analyze_request(case["input"])

    items = [item.as_dict() for item in requirements]

    confirmed = [
        item for item in items
        if item["status"] == "Confirmed"
    ]

    # 1. Evidence traceability
    evidence_pass = sum(
        1 for item in confirmed
        if item["evidence"]
        and item["evidence"] in case["input"]
    )

    evidence_total = len(confirmed)

    # 2. Ambiguity detection coverage
    unclear_items = [
        item for item in items
        if item["status"] == "Unclear"
    ]

    unclear_evidence = " ".join(
        str(item["evidence"] or "").lower()
        for item in unclear_items
    )

    expected_unclear = case.get("expected_unclear_phrases", [])

    ambiguity_pass = sum(
        1 for phrase in expected_unclear
        if phrase.lower() in unclear_evidence
    )

    ambiguity_total = len(expected_unclear)

    # 3. Missing information coverage
    unresolved = " ".join(
        [
            str(item["requirement"])
            for item in items
            if item["status"] != "Confirmed"
        ] + questions
    ).lower()

    expected_missing = case.get("expected_missing_themes", [])

    missing_pass = sum(
        1 for theme in expected_missing
        if significant_words(theme) & significant_words(unresolved)
    )

    missing_total = len(expected_missing)
    uncovered_missing = [
    theme for theme in expected_missing
    if not (
        significant_words(theme)
        & significant_words(unresolved)
    )
]
    # 4. Forbidden / future / excluded scope violations
    confirmed_evidence = " ".join(
        str(item["evidence"] or "").lower()
        for item in confirmed
    )

    forbidden = case.get("forbidden_terms", [])

    future_or_excluded = (
        case.get("future_scope_evidence", [])
        + case.get("exclusion_evidence", [])
    )

    restricted_terms = forbidden + future_or_excluded

    violations = [
        phrase for phrase in restricted_terms
        if phrase.lower() in confirmed_evidence
    ]

    return {
        "id": case["id"],
        "classification": case.get("classification", "unknown"),
        "evidence_pass": evidence_pass,
        "evidence_total": evidence_total,
        "ambiguity_pass": ambiguity_pass,
        "ambiguity_total": ambiguity_total,
        "missing_pass": missing_pass,
        "missing_total": missing_total,
        "violations": violations,
        "uncovered_missing": uncovered_missing,
    }


def percentage(passed: int, total: int) -> float:
    if total == 0:
        return 100.0
    return passed / total * 100


def main() -> None:
    if not FIXTURE_PATH.exists():
        print(f"Dataset not found: {FIXTURE_PATH}")
        return

    cases = json.loads(
        FIXTURE_PATH.read_text(encoding="utf-8")
    )

    results = [
        evaluate_case(case)
        for case in cases
    ]

    evidence_pass = sum(r["evidence_pass"] for r in results)
    evidence_total = sum(r["evidence_total"] for r in results)

    ambiguity_pass = sum(r["ambiguity_pass"] for r in results)
    ambiguity_total = sum(r["ambiguity_total"] for r in results)

    missing_pass = sum(r["missing_pass"] for r in results)
    missing_total = sum(r["missing_total"] for r in results)

    violation_count = sum(
        len(r["violations"]) for r in results
    )

    violation_cases = sum(
        bool(r["violations"]) for r in results
    )

    print("\n" + "=" * 55)
    print("          BRIEFREADY EVALUATION REPORT")
    print("=" * 55)

    print(f"\nTotal test cases: {len(cases)}")

    print("\n1. Evidence Traceability")
    print(
        f"   {evidence_pass}/{evidence_total} "
        f"({percentage(evidence_pass, evidence_total):.2f}%)"
    )

    print("\n2. Ambiguity Detection Coverage")
    print(
        f"   {ambiguity_pass}/{ambiguity_total} "
        f"({percentage(ambiguity_pass, ambiguity_total):.2f}%)"
    )

    print("\n3. Missing Information Coverage")
    print(
        f"   {missing_pass}/{missing_total} "
        f"({percentage(missing_pass, missing_total):.2f}%)"
    )

    print("\n4. Forbidden Scope Violations")
    print(f"   Violating cases: {violation_cases}/{len(cases)}")
    print(f"   Total detected violations: {violation_count}")
    print(
        f"   Violation rate: "
        f"{percentage(violation_cases, len(cases)):.2f}%"
    )

    print("\nDataset classification:")
    distribution = Counter(
        case.get("classification", "unknown")
        for case in cases
    )

    for label, count in distribution.items():
        print(f"   {label}: {count}")

    print("\n" + "=" * 55)

    report_path = Path(__file__).parent / "evaluation_report.json"

    report_path.write_text(
        json.dumps(results, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print(f"Detailed report saved to: {report_path}")


if __name__ == "__main__":
    main()
