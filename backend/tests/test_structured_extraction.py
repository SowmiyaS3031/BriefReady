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
    def test_clothing_store_request_recognizes_explicit_requirements(self) -> None:
        request = (
            "Build a modern website for a clothing store. "
            "It should have a homepage, product listing page, "
            "product details page, shopping cart and checkout. "
            "The website should work well on mobile phones. "
            "Complete the project as soon as possible."
        )

        requirements, questions = analyze_request(request)
        by_name = {item.requirement: item for item in requirements}

        self.assertEqual(by_name["Business type"].status, "Confirmed")
        self.assertIn("clothing store", by_name["Business type"].evidence.lower())

        self.assertEqual(by_name["Responsive behavior"].status, "Confirmed")
        self.assertIn("mobile phones", by_name["Responsive behavior"].evidence.lower())

        pages_evidence = by_name["Website type/pages"].evidence.lower()
        self.assertIn("homepage", pages_evidence)
        self.assertIn("product listing page", pages_evidence)
        self.assertIn("product details page", pages_evidence)

        question_text = " ".join(questions).lower()
        self.assertNotIn("business type", question_text)
        self.assertNotIn("responsive behavior", question_text)


if __name__ == "__main__":
    unittest.main()
