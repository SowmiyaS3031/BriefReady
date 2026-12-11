from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, field_validator

from analyzer import Requirement, analyze_request, build_clarification_questions
from evidence_validator import validate_requirements
from gemini_service import analyze_with_gemini

from analyzer import Requirement, analyze_request, build_clarification_questions, classify_request
from risk_engine import analyze_project_risks
app = FastAPI(title="BriefReady API")

from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://briefready-vercel-m8xwo785e-brief-ready3.vercel.app"
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)



class AnalyzeRequest(BaseModel):
    """Input payload for the rule-based requirement analyzer."""

    model_config = ConfigDict(str_strip_whitespace=True)

    request: str

    @field_validator("request")
    @classmethod
    def request_must_not_be_empty(cls, value: str) -> str:
        if not value:
            raise ValueError("request must not be empty")
        return value


@app.get("/")
def read_root() -> dict[str, str]:
    """Return a welcome message and the API's running status."""
    return {
        "message": "Welcome to BriefReady!",
        "status": "running",
    }


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return the health status of the API."""
    return {"status": "healthy"}


@app.post("/analyze")
def analyze_requirements(payload: AnalyzeRequest) -> dict[str, object]:
    """Analyze requirements and generate project risk intelligence."""

    gemini_analysis = analyze_with_gemini(payload.request)

    if gemini_analysis is None:
        requirements, _ = analyze_request(payload.request)
        analysis_source = "rule_based_fallback"
    else:
        requirements = [
            Requirement(
                requirement=item.requirement,
                status=item.status,
                evidence=item.evidence,
            )
            for item in gemini_analysis.requirements
        ]
        analysis_source = "gemini"

    # Validate requirements first.
    requirements = validate_requirements(
        payload.request,
        requirements,
    )

    # Generate clarification questions.
    clarification_questions = build_clarification_questions(
        payload.request,
        requirements,
    )

    # Identify project context.
    project_context = classify_request(payload.request)

    # Generate risk analysis.
    risk_analysis = analyze_project_risks(
        requirements,
        project_context,
    )

    return {
        "original_request": payload.request,
        "requirements": [item.as_dict() for item in requirements],
        "clarification_questions": clarification_questions,
        "analysis_source": analysis_source,
        "risk_analysis": risk_analysis,
    }