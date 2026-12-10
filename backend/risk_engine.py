
"""Project readiness and risk intelligence engine."""

from dataclasses import dataclass

from analyzer import ProjectContext, Requirement


@dataclass(frozen=True)
class RiskRule:
    requirement_names: tuple[str, ...]
    category: str
    impact: str
    reason: str
    recommended_action: str
    project_types: tuple[str, ...] = ()


RISK_RULES = (
    RiskRule(
        requirement_names=("Budget",),
        category="Quotation Risk",
        impact="High",
        reason="The project budget is not clearly established.",
        recommended_action="Confirm the client's budget before preparing a quotation.",
    ),
    RiskRule(
        requirement_names=("Core features", "Core functionality"),
        category="Scope Risk",
        impact="High",
        reason="The project's core functionality is not clearly established.",
        recommended_action="Confirm the essential features and expected functionality.",
    ),
    RiskRule(
        requirement_names=("Deadline",),
        category="Schedule Risk",
        impact="High",
        reason="The project deadline is not clearly established.",
        recommended_action="Confirm the expected completion date with the client.",
    ),
    RiskRule(
        requirement_names=("Content", "Content owner"),
        category="Content Dependency Risk",
        impact="Medium",
        reason="Content requirements or content ownership are unclear.",
        recommended_action="Confirm who will provide and approve the project content.",
        project_types=("website", "ecommerce"),
    ),
    RiskRule(
        requirement_names=("Hosting/domain",),
        category="Deployment Risk",
        impact="Medium",
        reason="Hosting or domain arrangements are not clearly established.",
        recommended_action="Confirm hosting, domain ownership and deployment responsibility.",
        project_types=("website", "ecommerce"),
    ),
    RiskRule(
        requirement_names=("Integrations",),
        category="Integration Risk",
        impact="Medium",
        reason="Required third-party integrations are not clearly established.",
        recommended_action="Confirm the external services and integration requirements.",
    ),
)


def detect_risks(
    requirements: list[Requirement],
    context: ProjectContext,
) -> list[dict[str, str]]:
    """Identify risks from unresolved, relevant project requirements."""

    requirement_map = {
        item.requirement.casefold(): item
        for item in requirements
    }

    risks: list[dict[str, str]] = []

    for rule in RISK_RULES:
        if rule.project_types and context.project_type not in rule.project_types:
            continue

        matching_requirement = next(
            (
                requirement_map[name.casefold()]
                for name in rule.requirement_names
                if name.casefold() in requirement_map
            ),
            None,
        )

        if matching_requirement is None:
            continue

        if matching_requirement.status not in {"Missing", "Unclear"}:
            continue

        risks.append(
            {
                "requirement": matching_requirement.requirement,
                "category": rule.category,
                "impact": rule.impact,
                "status": matching_requirement.status,
                "reason": rule.reason,
                "recommended_action": rule.recommended_action,
            }
        )

    return risks


def calculate_readiness(
    requirements: list[Requirement],
    risks: list[dict[str, str]],
) -> str:
    """Determine readiness from confirmed requirements and detected risks."""

    if not requirements:
        return "Not Ready"

    if not any(item.status == "Confirmed" for item in requirements):
        return "Not Ready"

    if risks:
        return "Needs Clarification"

    if any(item.status in {"Missing", "Unclear"} for item in requirements):
        return "Needs Clarification"

    return "Ready to Start"


def analyze_project_risks(
    requirements: list[Requirement],
    context: ProjectContext,
) -> dict[str, object]:
    """Generate project readiness and risk intelligence."""

    risks = detect_risks(requirements, context)
    readiness = calculate_readiness(requirements, risks)

    return {
        "readiness": readiness,
        "total_risks": len(risks),
        "risks": risks,
    }
