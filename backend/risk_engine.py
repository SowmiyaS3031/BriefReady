
"""Project readiness and risk intelligence engine."""

from dataclasses import dataclass

from analyzer import ProjectContext, Requirement
from gemini_service import predict_risks_with_gemini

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
    
   
    RiskRule(
        requirement_names=("Development team size", "Team size", "Team members"),
        category="Resource Risk",
        impact="Medium",
        reason="The project team size and resource availability are unclear.",
        recommended_action="Confirm team size, responsibilities and required technical skills.",
    ),
   

    RiskRule(
        requirement_names=(
            "Technology stack",
            "Technical architecture",
            "Security requirements",
            "Payment gateway integrations",
            "Platform requirements",
        ),
        category="Technical Risk",
        impact="High",
        reason="Important technical architecture or implementation details are unclear.",
        recommended_action="Confirm the technology stack, architecture, security requirements and required integrations before development.",
    ),

)


def detect_risks(
    requirements: list[Requirement],
    context: ProjectContext,
) -> list[dict[str, str]]:
    """Identify risks from unresolved, relevant project requirements."""

    requirement_map = {
        item.requirement.casefold().strip(): item
        for item in requirements
    }

    risks: list[dict[str, str]] = []

    for rule in RISK_RULES:
        if (
            rule.project_types
            and context.project_type not in rule.project_types
        ):
            continue

        matching_requirement = None

        for name in rule.requirement_names:
            for requirement_name, item in requirement_map.items():
                if (
                    name.casefold() in requirement_name
                    or requirement_name in name.casefold()
                ):
                    matching_requirement = item
                    break

            if matching_requirement is not None:
                break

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
    original_request: str = "",
) -> dict[str, object]:
    """Generate AI-powered project readiness and risk intelligence."""

    # Keep the existing rule-based engine as a reliable fallback.
    fallback_risks = detect_risks(requirements, context)

    ai_result = None

    if original_request:
        requirement_data = [
            {
                "requirement": item.requirement,
                "status": item.status,
                "evidence": getattr(item, "evidence", None),
            }
            for item in requirements
        ]

        ai_result = predict_risks_with_gemini(
            original_request,
            requirement_data,
        )

    if ai_result is not None:
        risks = [
            risk.model_dump()
            for risk in ai_result.risks
        ]
    else:
        risks = [
            {
                **risk,
                "potential_impact": risk["reason"],
            }
            for risk in fallback_risks
        ]

    readiness = calculate_readiness(requirements, risks)

    return {
        "readiness": readiness,
        "total_risks": len(risks),
        "risks": risks,
        "prediction_source": (
            "Gemini AI" if ai_result is not None else "Rule-based fallback"
        ),
    }
