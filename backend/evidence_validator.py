
"""Independent validation of requirement evidence."""

from dataclasses import replace
import re

from analyzer import Requirement


VALID_STATUSES = {"Confirmed", "Unclear", "Missing"}


def _is_exact_evidence(original_request: str, evidence: str | None) -> bool:
    """Return whether evidence is a non-empty, case-sensitive substring."""
    return bool(evidence) and evidence in original_request



def _is_semantically_supported(
    requirement: Requirement, evidence: str | None
) -> bool:
    """Reject only clearly incompatible evidence pairings."""
    if not evidence:
        return False

    name = requirement.requirement.casefold()
    phrase = evidence.casefold().strip()

    if name in {"core features", "core functionality"}:
        has_page_only_evidence = bool(
            re.search(
                r"\b(?:pages?|home|about|contact(?!\s+form\b)|courses?)\b",
                phrase,
            )
        ) and not re.search(
            r"\b(?:shopping cart|cart|checkout|payment|booking|search functionality|"
            r"view|display|show|submit|send|enquir(?:y|ies)|register|"
            r"sign up|book|search|add|manage|track)\b",
            phrase,
        )

        has_vague_evidence = bool(
            re.search(
                r"\b(?:by|within|quickly|soon|asap|modern|professional|"
                r"attractive|easy to use|mobile[- ]friendly)\b",
                phrase,
            )
        )

        if has_page_only_evidence or has_vague_evidence:
            return False

    if "role" in name and re.search(
        r"\b(?:poster|portal|website|web application|app|system|project|we|it|this)\b",
        phrase,
    ):
        return False

    return True


def validate_requirements(
    original_request: str, requirements: list[Requirement]
) -> list[Requirement]:
    """Validate evidence without inventing or rewriting any text.

    Evidence is checked against the original request exactly. Invalid evidence is
    removed because it cannot support a requirement. A Confirmed requirement
    without valid evidence is downgraded to Unclear.
    """
    validated: list[Requirement] = []

    for item in requirements:
        if item.status == "Missing":
            validated.append(replace(item, status="Missing", evidence=None))
            continue

        evidence_is_valid = (
            _is_exact_evidence(original_request, item.evidence)
            and _is_semantically_supported(item, item.evidence)
        )

        if item.status == "Confirmed" and not evidence_is_valid:
            validated.append(replace(item, status="Unclear", evidence=None))
            continue

        if item.status == "Unclear" and not evidence_is_valid:
            validated.append(replace(item, evidence=None))
            continue

        if item.status not in VALID_STATUSES:
            validated.append(replace(item, status="Unclear", evidence=None))
            continue

        validated.append(item)

    return validated
