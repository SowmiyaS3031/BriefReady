import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from gemini_service import AIAnalysis, AIRequirement, analyze_with_gemini
from main import AnalyzeRequest, analyze_requirements, app


class GeminiServiceTests(unittest.TestCase):
    def test_valid_structured_response_uses_configured_model(self) -> None:
        parsed = AIAnalysis(
            requirements=[
                AIRequirement(
                    requirement="Website", status="Confirmed", evidence="website"
                )
            ],
            clarification_questions=[
                "Who is it for?", "What is the deadline?", "What is the budget?"
            ],
        )
        generate_content = Mock(
            return_value=SimpleNamespace(text=parsed.model_dump_json())
        )
        fake_client = SimpleNamespace(
            models=SimpleNamespace(generate_content=generate_content)
        )

        with patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "gemini-test"},
        ):
            with patch("gemini_service.genai.Client", return_value=fake_client):
                result = analyze_with_gemini("Build a website")

        self.assertIsNotNone(result)
        self.assertEqual(result.requirements[0].evidence, "website")
        call = generate_content.call_args.kwargs
        self.assertEqual(call["model"], "gemini-test")
        self.assertEqual(call["contents"], "Build a website")
        self.assertEqual(call["config"].response_mime_type, "application/json")
        self.assertIs(call["config"].response_schema, AIAnalysis)

    def test_missing_api_key_returns_fallback_signal(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            with patch("gemini_service.genai.Client") as gemini_client:
                with self.assertLogs("gemini_service", level="WARNING") as logs:
                    result = analyze_with_gemini("Build a website")

        self.assertIsNone(result)
        gemini_client.assert_not_called()
        self.assertIn("GEMINI_API_KEY is not configured", logs.output[0])

    def test_api_failure_returns_fallback_signal(self) -> None:
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            with patch(
                "gemini_service.genai.Client",
                side_effect=RuntimeError(
                    "request failed for test-key: Build a website"
                ),
            ):
                with self.assertLogs("gemini_service", level="ERROR") as logs:
                    result = analyze_with_gemini("Build a website")

        self.assertIsNone(result)
        self.assertIn("Gemini request failed", logs.output[0])
        self.assertNotIn("test-key", logs.output[0])
        self.assertNotIn("Build a website", logs.output[0])

    def test_invalid_or_incomplete_response_returns_fallback_signal(self) -> None:
        generate_content = Mock(return_value=SimpleNamespace(text='{"requirements": []}'))
        fake_client = SimpleNamespace(
            models=SimpleNamespace(generate_content=generate_content)
        )

        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            with patch("gemini_service.genai.Client", return_value=fake_client):
                result = analyze_with_gemini("Build a website")

        self.assertIsNone(result)


class GeminiOrchestrationTests(unittest.TestCase):
    def test_gemini_questions_are_regenerated_from_current_requirements(self) -> None:
        gemini_result = AIAnalysis(
            requirements=[
                AIRequirement(
                    requirement="Website", status="Confirmed", evidence="website"
                ),
                AIRequirement(requirement="Budget", status="Missing"),
                AIRequirement(requirement="Core features", status="Missing"),
            ],
            clarification_questions=[
                "What does quickly mean for the delivery deadline?",
                "Should it include a product catalog, checkout, and payments?",
                "What budget should the project stay within?",
            ],
        )

        with patch("main.analyze_with_gemini", return_value=gemini_result):
            response = analyze_requirements(
                AnalyzeRequest(request="Build a professional website for a college.")
            )

        question_text = " ".join(response["clarification_questions"]).lower()
        self.assertNotIn("quickly", question_text)
        self.assertNotIn("catalog", question_text)
        self.assertIn("budget", question_text)
        self.assertIn("features", question_text)

    def test_invalid_gemini_evidence_is_validated_before_response(self) -> None:
        gemini_result = AIAnalysis(
            requirements=[
                AIRequirement(
                    requirement="Mobile app",
                    status="Confirmed",
                    evidence="mobile app",
                )
            ],
            clarification_questions=[
                "Who is it for?", "What is the deadline?", "What is the budget?"
            ],
        )

        with patch("main.analyze_with_gemini", return_value=gemini_result):
            response = analyze_requirements(AnalyzeRequest(request="Build a website"))

        self.assertEqual(response["analysis_source"], "gemini")
        self.assertEqual(response["requirements"][0]["status"], "Unclear")
        self.assertIsNone(response["requirements"][0]["evidence"])

    def test_missing_gemini_requirement_evidence_is_forced_to_null(self) -> None:
        gemini_result = AIAnalysis(
            requirements=[
                AIRequirement(
                    requirement="Budget", status="Missing", evidence="budget"
                )
            ],
            clarification_questions=[
                "Who is it for?", "What is the deadline?", "What is the budget?"
            ],
        )

        with patch("main.analyze_with_gemini", return_value=gemini_result):
            response = analyze_requirements(AnalyzeRequest(request="Build a website"))

        self.assertEqual(response["requirements"][0]["status"], "Missing")
        self.assertIsNone(response["requirements"][0]["evidence"])

    def test_missing_key_uses_rule_based_fallback(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            response = analyze_requirements(AnalyzeRequest(request="Build a website"))

        self.assertEqual(response["analysis_source"], "rule_based_fallback")
        self.assertIn("requirements", response)
        self.assertIn("clarification_questions", response)


class APIContractTests(unittest.TestCase):
    def test_existing_get_endpoints_and_post_response_structure(self) -> None:
        client = TestClient(app)

        root = client.get("/")
        health = client.get("/health")
        with patch("main.analyze_with_gemini", return_value=None):
            analysis = client.post("/analyze", json={"request": "Build a website"})

        self.assertEqual(root.status_code, 200)
        self.assertEqual(health.status_code, 200)
        self.assertEqual(analysis.status_code, 200)
        self.assertEqual(
            set(analysis.json()),
            {
                "original_request",
                "requirements",
                "clarification_questions",
                "analysis_source",
                "risk_analysis",
            },
        )

    def test_empty_request_is_rejected(self) -> None:
        client = TestClient(app)
        response = client.post("/analyze", json={"request": "   "})

        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
