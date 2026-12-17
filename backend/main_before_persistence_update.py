
from datetime import datetime, timezone
from pathlib import Path
import os

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, field_validator
from supabase import create_client

from analyzer import (
    Requirement,
    analyze_request,
    build_clarification_questions,
    classify_request,
)
from evidence_validator import validate_requirements
from gemini_service import analyze_with_gemini
from risk_engine import analyze_project_risks


# Load environment variables from backend/.env
load_dotenv(Path(__file__).with_name(".env"))


app = FastAPI(title="BriefReady API")


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://briefready-vercel.vercel.app",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "apikey"],
)


def get_supabase():
    """Create a Supabase client using the backend-only secret key."""
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

    if not url or not key:
        raise HTTPException(
            status_code=503,
            detail="Supabase configuration is missing.",
        )

    try:
        return create_client(url, key)
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Could not initialize the database connection.",
        )


class AnalyzeRequest(BaseModel):
    """Input payload for the requirement analyzer."""

    model_config = ConfigDict(str_strip_whitespace=True)

    request: str

    @field_validator("request")
    @classmethod
    def request_must_not_be_empty(cls, value: str) -> str:
        if not value:
            raise ValueError("request must not be empty")
        return value


class ProjectSaveRequest(BaseModel):
    """Data required to save or update a project."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str
    original_request: str
    analysis: dict[str, object]

    @field_validator("name", "original_request")
    @classmethod
    def fields_must_not_be_empty(cls, value: str) -> str:
        if not value:
            raise ValueError("This field must not be empty.")
        return value


@app.get("/")
def read_root() -> dict[str, str]:
    return {
        "message": "Welcome to BriefReady!",
        "status": "running",
    }


@app.get("/health")
def health_check() -> dict[str, str]:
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

    requirements = validate_requirements(
        payload.request,
        requirements,
    )

    clarification_questions = build_clarification_questions(
        payload.request,
        requirements,
    )

    project_context = classify_request(payload.request)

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


@app.post("/projects")
def save_project(payload: ProjectSaveRequest) -> dict[str, object]:
    """Save a generated project analysis to Supabase."""

    try:
        supabase = get_supabase()

        project_data = {
            "name": payload.name,
            "original_request": payload.original_request,
            "analysis": payload.analysis,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        result = (
            supabase.table("projects")
            .insert(project_data)
            .execute()
        )

        if not result.data:
            raise HTTPException(
                status_code=500,
                detail="Project could not be saved.",
            )

        return {
            "success": True,
            "message": "Project saved successfully.",
            "project": result.data[0],
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to save project.",
        )


@app.get("/projects")
def list_projects() -> dict[str, object]:
    """Retrieve all saved projects."""

    try:
        supabase = get_supabase()

        result = (
            supabase.table("projects")
            .select("id,name,created_at")
            .order("created_at", desc=True)
            .execute()
        )

        return {
            "success": True,
            "projects": result.data or [],
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve projects.",
        )


@app.get("/projects/{project_id}")
def get_project(project_id: str) -> dict[str, object]:
    """Retrieve one saved project with its complete analysis."""

    try:
        supabase = get_supabase()

        result = (
            supabase.table("projects")
            .select("*")
            .eq("id", project_id)
            .limit(1)
            .execute()
        )

        if not result.data:
            raise HTTPException(
                status_code=404,
                detail="Project not found.",
            )

        return {
            "success": True,
            "project": result.data[0],
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve the project.",
        )


@app.put("/projects/{project_id}")
def update_project(
    project_id: str,
    payload: ProjectSaveRequest,
) -> dict[str, object]:
    """Update an existing saved project."""

    try:
        supabase = get_supabase()

        updated_data = {
            "name": payload.name,
            "original_request": payload.original_request,
            "analysis": payload.analysis,
        }

        result = (
            supabase.table("projects")
            .update(updated_data)
            .eq("id", project_id)
            .select("*")
            .execute()
        )

        if not result.data:
            raise HTTPException(
                status_code=404,
                detail="Project not found.",
            )

        return {
            "success": True,
            "message": "Project updated successfully.",
            "project": result.data[0],
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to update the project.",
        )
