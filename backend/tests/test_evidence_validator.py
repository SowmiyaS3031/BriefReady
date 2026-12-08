import unittest

from analyzer import Requirement
from evidence_validator import validate_requirements


class EvidenceValidatorTests(unittest.TestCase):
    def test_preserves_exact_confirmed_evidence(self) -> None:
        original = "Build a website for customers"
        requirement = Requirement("Website", "Confirmed", "website")

        result = validate_requirements(original, [requirement])

        self.assertEqual(result[0], requirement)

    def test_downgrades_evidence_not_present_in_original_request(self) -> None:
        requirement = Requirement("Website", "Confirmed", "mobile app")

        result = validate_requirements("Build a website", [requirement])

        self.assertEqual(result[0].status, "Unclear")
        self.assertIsNone(result[0].evidence)

    def test_downgrades_confirmed_requirement_with_missing_evidence(self) -> None:
        requirement = Requirement("Website", "Confirmed", None)

        result = validate_requirements("Build a website", [requirement])

        self.assertEqual(result[0].status, "Unclear")
        self.assertIsNone(result[0].evidence)

    def test_rejects_incorrect_confirmed_status_with_wrong_case_evidence(self) -> None:
        requirement = Requirement("Website", "Confirmed", "Website")

        result = validate_requirements("Build a website", [requirement])

        self.assertEqual(result[0].status, "Unclear")
        self.assertIsNone(result[0].evidence)

    def test_missing_requirement_always_has_null_evidence(self) -> None:
        requirement = Requirement("Budget", "Missing", "budget")

        result = validate_requirements("Set a budget", [requirement])

        self.assertEqual(result[0].status, "Missing")
        self.assertIsNone(result[0].evidence)

    def test_preserves_case_and_whitespace_in_exact_evidence(self) -> None:
        original = "  Build a Modern website  "
        requirement = Requirement("Design", "Unclear", "Modern")

        result = validate_requirements(original, [requirement])

        self.assertEqual(result[0].evidence, "Modern")

        whitespace_mismatch = Requirement("Design", "Unclear", "  Modern")
        mismatch_result = validate_requirements(original, [whitespace_mismatch])
        self.assertIsNone(mismatch_result[0].evidence)

    def test_rejects_semantically_incompatible_core_feature_evidence(self) -> None:
        requirement = Requirement("Core features", "Confirmed", "Contact pages")

        result = validate_requirements(
            "Create a website with Contact pages", [requirement]
        )

        self.assertEqual(result[0].status, "Unclear")
        self.assertIsNone(result[0].evidence)

    def test_rejects_project_noun_as_role_evidence(self) -> None:
        requirement = Requirement("User role", "Confirmed", "The website")

        result = validate_requirements(
            "The website should be mobile-friendly", [requirement]
        )

        self.assertEqual(result[0].status, "Unclear")
        self.assertIsNone(result[0].evidence)


if __name__ == "__main__":
    unittest.main()
