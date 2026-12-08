import unittest

from analyzer import _extract_explicit_facts, analyze_request


class StructuredFactExtractionTests(unittest.TestCase):
    def test_extracts_quantity(self) -> None:
        facts = _extract_explicit_facts("Prepare a report with 12 charts.")

        quantity = [fact for fact in facts if fact.category == "quantity"]
        self.assertEqual(len(quantity), 1)
        self.assertEqual(quantity[0].value, "12 charts")
        self.assertEqual(quantity[0].evidence, "12 charts")

    def test_extracts_individual_features(self) -> None:
        facts = _extract_explicit_facts(
            "Users should be able to create tasks, assign tasks, and archive tasks."
        )

        evidence = {fact.evidence for fact in facts if fact.category == "feature"}
        self.assertTrue({"create tasks", "assign tasks", "archive tasks"} <= evidence)

    def test_extracts_workflow(self) -> None:
        facts = _extract_explicit_facts(
            "Team members can review requests and approve submissions."
        )

        workflows = [fact for fact in facts if fact.category == "workflow"]
        self.assertTrue(any("Team members can review requests" in fact.evidence for fact in workflows))

    def test_extracts_role_and_audience(self) -> None:
        facts = _extract_explicit_facts(
            "Build a portal for volunteer coordinators. Coordinators can approve shifts."
        )

        self.assertTrue(any(fact.category == "project_context" and "volunteer coordinators" in fact.evidence for fact in facts))
        self.assertTrue(any(fact.category == "role" and fact.evidence == "Coordinators" for fact in facts))

    def test_extracts_project_context(self) -> None:
        facts = _extract_explicit_facts("Create a dashboard for a regional clinic.")

        contexts = [fact for fact in facts if fact.category == "project_context"]
        self.assertEqual(contexts[0].evidence, "for a regional clinic")
        self.assertEqual(contexts[0].scope, "current")

    def test_preserves_exact_evidence(self) -> None:
        request = "Build a dashboard with 3 screens for Analysts."
        facts = _extract_explicit_facts(request)

        self.assertTrue(facts)
        for fact in facts:
            self.assertIn(fact.evidence, request)

    def test_future_scope_is_not_current_confirmed(self) -> None:
        request = "Build a store. In the future, we may add subscriptions."
        facts = _extract_explicit_facts(request)

        future = [fact for fact in facts if "subscriptions" in fact.evidence]
        self.assertTrue(future)
        self.assertTrue(all(fact.scope == "future" for fact in future))
        requirements, _ = analyze_request(request)
        self.assertFalse(any("subscriptions" in (item.evidence or "") for item in requirements if item.status == "Confirmed"))

    def test_explicitly_excluded_feature_is_not_confirmed(self) -> None:
        request = "Build a landing page. No payment feature and no user login are needed."
        facts = _extract_explicit_facts(request)

        excluded = [fact for fact in facts if fact.category == "exclusion"]
        self.assertTrue(excluded)
        self.assertTrue(all(fact.scope == "excluded" for fact in excluded))
        requirements, _ = analyze_request(request)
        confirmed_text = " ".join(item.evidence or "" for item in requirements if item.status == "Confirmed").lower()
        self.assertNotIn("payment feature", confirmed_text)
        self.assertNotIn("user login", confirmed_text)

    def test_duplicate_facts_are_not_returned(self) -> None:
        request = "Users can track orders. Users can track orders."
        facts = _extract_explicit_facts(request)
        evidence = [fact.evidence for fact in facts if fact.category == "feature"]

        self.assertEqual(evidence.count("track orders"), 1)
        requirements, _ = analyze_request(request)
        self.assertEqual(
            sum(item.evidence == "track orders" for item in requirements),
            1,
        )


if __name__ == "__main__":
    unittest.main()
