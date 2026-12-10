
import unittest

from analyzer import Requirement, classify_request
from risk_engine import (
    analyze_project_risks,
    calculate_readiness,
    detect_risks,
)


class RiskEngineTests(unittest.TestCase):

    def test_missing_budget_creates_quotation_risk(self):
        context = classify_request("Build a college website")
        requirements = [
            Requirement("Budget", "Missing", None),
        ]

        risks = detect_risks(requirements, context)

        self.assertEqual(len(risks), 1)
        self.assertEqual(risks[0]["category"], "Quotation Risk")
        self.assertEqual(risks[0]["impact"], "High")

    def test_unclear_deadline_creates_schedule_risk(self):
        context = classify_request("Build a college website")
        requirements = [
            Requirement("Deadline", "Unclear", "soon"),
        ]

        risks = detect_risks(requirements, context)

        self.assertEqual(len(risks), 1)
        self.assertEqual(risks[0]["category"], "Schedule Risk")

    def test_confirmed_budget_does_not_create_risk(self):
        context = classify_request("Build a college website")
        requirements = [
            Requirement("Budget", "Confirmed", "₹50,000"),
        ]

        risks = detect_risks(requirements, context)

        self.assertEqual(risks, [])

    def test_missing_website_content_creates_content_risk(self):
        context = classify_request("Build a college website")
        requirements = [
            Requirement("Content", "Missing", None),
        ]

        risks = detect_risks(requirements, context)

        self.assertEqual(len(risks), 1)
        self.assertEqual(
            risks[0]["category"],
            "Content Dependency Risk",
        )

    def test_logo_design_does_not_get_hosting_risk(self):
        context = classify_request("Design a logo for a clothing brand")
        requirements = [
            Requirement("Hosting/domain", "Missing", None),
        ]

        risks = detect_risks(requirements, context)

        self.assertEqual(risks, [])
    
    def test_logo_design_does_not_get_content_risk(self):
        context = classify_request("Design a logo for a clothing brand")
        requirements = [
            Requirement("Content", "Missing", None),
        ]

        risks = detect_risks(requirements, context)

        self.assertEqual(risks, [])

    def test_all_confirmed_requirements_return_ready_to_start(self):
        context = classify_request("Build a college website")
        requirements = [
            Requirement("Budget", "Confirmed", "50000"),
            Requirement("Core features", "Confirmed", "Course details"),
            Requirement("Deadline", "Confirmed", "30 days"),
            Requirement("Content", "Confirmed", "Client provides content"),
            Requirement("Hosting/domain", "Confirmed", "Domain available"),
        ]

        result = analyze_project_risks(requirements, context)

        self.assertEqual(result["readiness"], "Ready to Start")
        self.assertEqual(result["total_risks"], 0)
        self.assertEqual(result["risks"], [])

    def test_multiple_missing_requirements_return_correct_risk_count(self):
        context = classify_request("Build a college website")
        requirements = [
            Requirement("Budget", "Missing", None),
            Requirement("Deadline", "Missing", None),
            Requirement("Content", "Missing", None),
            Requirement("Hosting/domain", "Missing", None),
        ]

        result = analyze_project_risks(requirements, context)

        self.assertEqual(result["readiness"], "Not Ready")
        self.assertEqual(result["total_risks"], 4)

    def test_missing_core_features_create_scope_risk(self):
        context = classify_request("Build an ecommerce website")
        requirements = [
            Requirement("Core features", "Missing", None),
        ]

        risks = detect_risks(requirements, context)

        self.assertEqual(len(risks), 1)
        self.assertEqual(risks[0]["category"], "Scope Risk")

    def test_no_requirements_means_not_ready(self):
        self.assertEqual(
            calculate_readiness([], []),
            "Not Ready",
        )

    def test_unresolved_risks_mean_needs_clarification(self):
        requirements = [
            Requirement("Website pages", "Confirmed", "Home page"),
            Requirement("Budget", "Missing", None),
        ]
        risks = [
            {"category": "Quotation Risk"},
        ]

        self.assertEqual(
            calculate_readiness(requirements, risks),
            "Needs Clarification",
        )

    def test_all_confirmed_requirements_mean_ready(self):
        requirements = [
            Requirement("Website pages", "Confirmed", "Home page"),
            Requirement("Budget", "Confirmed", "₹50,000"),
        ]

        self.assertEqual(
            calculate_readiness(requirements, []),
            "Ready to Start",
        )

    def test_project_risk_analysis_returns_expected_structure(self):
        request = "Build a college website with Home and About pages."
        context = classify_request(request)
        requirements = [
            Requirement("Website type/pages", "Confirmed", "Home and About pages"),
            Requirement("Budget", "Missing", None),
        ]

        result = analyze_project_risks(requirements, context)

        self.assertEqual(result["readiness"], "Needs Clarification")
        self.assertEqual(result["total_risks"], 1)
        self.assertEqual(len(result["risks"]), 1)
        self.assertIn("recommended_action", result["risks"][0])
    def test_ecommerce_request_detects_budget_content_and_hosting_risks(self):
        from analyzer import analyze_request

        request = (
            "Build an e-commerce website for a fashion brand "
            "with product listings and checkout."
        )

        requirements, _ = analyze_request(request)
        context = classify_request(request)

        result = analyze_project_risks(requirements, context)

        self.assertEqual(result["readiness"], "Needs Clarification")
        self.assertEqual(result["total_risks"], 4)

        risk_requirements = {
            risk["requirement"] for risk in result["risks"]
        }

        self.assertEqual(
            risk_requirements,
            {"Budget", "Deadline", "Content", "Hosting/domain"},
        )

if __name__ == "__main__":
    unittest.main()
