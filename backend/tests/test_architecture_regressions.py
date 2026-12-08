import unittest

from analyzer import analyze_request, classify_request
from evidence_validator import validate_requirements


def by_name(request: str):
    requirements, questions = analyze_request(request)
    return {item.requirement: item for item in requirements}, questions


class ArchitectureRegressionTests(unittest.TestCase):
    def test_type_and_domain_are_independent(self):
        context = classify_request("Build a hospital appointment booking website")
        self.assertEqual(context.project_type, "website")
        self.assertEqual(context.domain, "healthcare")

    def test_explicit_roles_features_and_integrations_are_preserved(self):
        items, _ = by_name("Build a hospital system where patients book appointments with doctors using Razorpay.")
        self.assertEqual(items["User roles"].status, "Confirmed")
        self.assertEqual(items["User roles"].evidence, "patients")
        self.assertEqual(items["Integrations"].evidence, "Razorpay")
        self.assertEqual(items["Appointment workflow"].status, "Confirmed")

    def test_unrelated_domain_decisions_do_not_leak(self):
        items, _ = by_name("Build an online banking application for account transactions.")
        names = set(items)
        self.assertNotIn("Workout tracking", names)
        self.assertNotIn("Product variants", names)
        self.assertNotIn("Restaurant reservations", names)
        self.assertIn("Security requirements", names)

    def test_booking_domains_do_not_receive_retail_product_decisions(self):
        items, _ = by_name("Build an online travel booking platform")
        self.assertNotIn("Product variants", items)
        self.assertNotIn("Add items to cart", items)
        self.assertIn("Cancellation policies", items)

    def test_mobile_friendly_is_not_mobile_application(self):
        context = classify_request("Build a mobile-friendly responsive website for a college")
        self.assertEqual(context.project_type, "website")
        items, _ = by_name("Build a mobile-friendly responsive website for a college")
        self.assertNotIn("Mobile app", items)

    def test_future_scope_is_not_current_confirmed_scope(self):
        items, _ = by_name("Build an online store. A mobile app may be considered in the future.")
        self.assertNotIn("Mobile app", items)
        self.assertEqual(items["Website or online store"].status, "Confirmed")

    def test_invalid_evidence_is_not_confirmed(self):
        from analyzer import Requirement

        result = validate_requirements("Build a website", [Requirement("Deployment", "Confirmed", "production")])
        self.assertEqual(result[0].status, "Unclear")
        self.assertIsNone(result[0].evidence)


if __name__ == "__main__":
    unittest.main()
