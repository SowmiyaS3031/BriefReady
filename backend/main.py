
from datetime import datetime, timezone
from pathlib import Path
import os
from typing import Literal
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, field_validator
from supabase import create_client
import re

from analyzer import (
    Requirement,
    analyze_request,
    build_clarification_questions,
    classify_request,
)
from evidence_validator import validate_requirements
from gemini_service import (
    analyze_with_gemini,
    compare_scope_with_gemini,
)
from risk_engine import analyze_project_risks


# Load environment variables from backend/.env
load_dotenv(Path(__file__).with_name(".env"))


app = FastAPI(title="BriefReady API")


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://briefready-vercel.vercel.app",
         "https://briefready-vercel-j5jz0l36d-brief-ready3.vercel.app",
    ],
    allow_credentials=False,
   allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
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
def get_current_user(authorization: str | None = Header(default=None)) -> dict[str, str]:
    """Verify the Supabase access token and return the authenticated user ID."""

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Authentication required.",
        )

    token = authorization.split(" ", 1)[1].strip()

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication token.",
        )

    try:
        response = get_supabase().auth.get_user(token)
        user = response.user if response else None

        if not user:
            raise HTTPException(
                status_code=401,
                detail="Invalid or expired authentication token.",
            )

        return {
    "user_id": str(user.id),
    "actor_name": str(user.email or user.id),
}

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token.",
        )
def verify_project_owner(
    project_id: str,
    user_id: str,
) -> None:
    """Ensure the project belongs to the authenticated user."""

    try:
        result = (
            get_supabase()
            .table("projects")
            .select("id")
            .eq("id", project_id)
            .eq("owner_id", user_id)
            .limit(1)
            .execute()
        )

        if not result.data:
            raise HTTPException(
                status_code=404,
                detail="Project not found.",
            )

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not verify project ownership.",
        )
 
def get_project_role(project_id: str, user_id: str) -> str:
    """Return the authenticated user's role for a project."""

    try:
        supabase = get_supabase()

        project_result = (
            supabase.table("projects")
            .select("id,owner_id,team_id")
            .eq("id", project_id)
            .limit(1)
            .execute()
        )

        if not project_result.data:
            raise HTTPException(status_code=404, detail="Project not found.")

        project = project_result.data[0]

        # Existing personal projects remain owner-only.
        if not project.get("team_id"):
            if project.get("owner_id") == user_id:
                return "owner"
            raise HTTPException(status_code=404, detail="Project not found.")

        # Team projects require active team membership.
        membership = (
            supabase.table("team_members")
            .select("role")
            .eq("team_id", project["team_id"])
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )

        if not membership.data:
            raise HTTPException(status_code=404, detail="Project not found.")

        return membership.data[0]["role"]

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not verify project access.",
        )


def require_project_roles(
    project_id: str,
    user_id: str,
    allowed_roles: set[str],
) -> str:
    """Verify project membership and enforce allowed roles."""

    role = get_project_role(project_id, user_id)

    if role not in allowed_roles:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to perform this action.",
        )

    return role
   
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

class ScopeCompareRequest(BaseModel):
    """Input required to compare project scope changes."""

    model_config = ConfigDict(str_strip_whitespace=True)

    original_requirements: list[str]
    client_changes: str

    @field_validator("original_requirements")
    @classmethod
    def original_requirements_must_not_be_empty(
        cls, value: list[str]
    ) -> list[str]:
        if not value or not any(item.strip() for item in value):
            raise ValueError("Original requirements must not be empty.")
        return value

    @field_validator("client_changes")
    @classmethod
    def client_changes_must_not_be_empty(cls, value: str) -> str:
        if not value:
            raise ValueError("Client changes must not be empty.")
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
class RiskMitigationRequest(BaseModel):
    """Data required to update a project's risk mitigation."""

    model_config = ConfigDict(str_strip_whitespace=True)

    risk_requirement: str
    risk_category: str
    status: Literal["Open", "In Progress", "Resolved"] = "Open"
    assigned_to: str = ""
    mitigation_notes: str = ""

    @field_validator("risk_requirement", "risk_category")
    @classmethod
    def required_fields_must_not_be_empty(cls, value: str) -> str:
        if not value:
            raise ValueError("This field must not be empty.")
        return value
class ReviewCreateRequest(BaseModel):
    """Data required to submit a project review."""

    model_config = ConfigDict(str_strip_whitespace=True)

    reviewer_name: str
    comment: str

    @field_validator("reviewer_name", "comment")
    @classmethod
    def fields_must_not_be_empty(cls, value: str) -> str:
        if not value:
            raise ValueError("This field must not be empty.")
        return value


class ReviewUpdateRequest(BaseModel):
    """Data required to update a project review."""

    model_config = ConfigDict(str_strip_whitespace=True)

    reviewer_name: str
    comment: str
    status: Literal["Pending", "Approved", "Changes Requested"]

    @field_validator("reviewer_name", "comment")
    @classmethod
    def fields_must_not_be_empty(cls, value: str) -> str:
        if not value:
            raise ValueError("This field must not be empty.")
        return value

class ReviewCreateRequest(BaseModel):
    """Data required to submit a project review."""

    model_config = ConfigDict(str_strip_whitespace=True)
    rating: int = Field(default=5, ge=1, le=5)
    priority: Literal["Low", "Medium", "High"] = "Medium"
    reviewer_name: str
    comment: str
    category: Literal["Bug", "Requirement", "Design", "Suggestion"] = "Suggestion"

    @field_validator("reviewer_name", "comment")
    @classmethod
    def fields_must_not_be_empty(cls, value: str) -> str:
        if not value:
            raise ValueError("This field must not be empty.")
        return value


class ReviewUpdateRequest(BaseModel):
    """Data required to update a project review."""

    model_config = ConfigDict(str_strip_whitespace=True)
    rating: int | None = Field(default=None, ge=1, le=5)
    priority: Literal["Low", "Medium", "High"] | None = None
    reviewer_name: str
    comment: str
    status: Literal["Pending", "Approved", "Changes Requested"]
    category: Literal["Bug", "Requirement", "Design", "Suggestion"] | None = None

    @field_validator("reviewer_name", "comment")
    @classmethod
    def fields_must_not_be_empty(cls, value: str) -> str:
        if not value:
            raise ValueError("This field must not be empty.")
        return value


class ReviewActionItemCreateRequest(BaseModel):
    """Data required to create a review action item."""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: str
    assigned_to: str = ""
    due_date: str | None = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_empty(cls, value: str) -> str:
        if not value:
            raise ValueError("Title must not be empty.")
        return value


class ReviewActionItemUpdateRequest(BaseModel):
    """Data required to update a review action item."""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: str
    assigned_to: str = ""
    status: Literal["Open", "In Progress", "Resolved"]
    due_date: str | None = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_empty(cls, value: str) -> str:
        if not value:
            raise ValueError("Title must not be empty.")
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


def rule_based_scope_comparison(
    original_requirements: list[str],
    client_changes: str,
) -> dict[str, object]:
    """Safely detect explicitly requested scope additions, changes and removals."""

    added = []
    modified = []
    removed = []

    originals = [item.strip() for item in original_requirements if item.strip()]

    lines = [
        item.strip()
        for item in re.split(r"[\n.!?;]+", client_changes)
        if item.strip()
    ]

    for line in lines:
        remove_match = re.match(
            r"^(?:please\s+)?(?:remove|delete|drop|exclude)\s+(?:the\s+)?(.+)$",
            line,
            re.IGNORECASE,
        )

        change_match = re.match(
            r"^(?:please\s+)?(?:change|replace|modify|update)\s+(.+?)\s+(?:to|with)\s+(.+)$",
            line,
            re.IGNORECASE,
        )

        add_match = re.match(
            r"^(?:please\s+)?(?:add|include|introduce|implement)\s+(.+)$",
            line,
            re.IGNORECASE,
        )

        if remove_match:
            target = remove_match.group(1).strip()
            match = next(
                (item for item in originals
                 if target.lower() in item.lower()
                 or item.lower() in target.lower()),
                None,
            )
            if match:
                removed.append(match)

        elif change_match:
            old_text = change_match.group(1).strip()
            new_text = change_match.group(2).strip()

            match = next(
                (item for item in originals
                 if old_text.lower() in item.lower()
                 or item.lower() in old_text.lower()),
                None,
            )

            if match:
                modified.append({
                    "original": match,
                    "updated": new_text,
                })

        elif add_match:
            new_requirement = add_match.group(1).strip()
            if new_requirement:
                added.append(new_requirement)

    return {
        "added": added,
        "modified": modified,
        "removed": removed,
    }


@app.post("/compare-scope")
def compare_project_scope(
    payload: ScopeCompareRequest,
) -> dict[str, object]:
    """Compare original project requirements with client changes."""

    comparison = compare_scope_with_gemini(
        payload.original_requirements,
        payload.client_changes,
    )

    if comparison is not None:
        return {
            "success": True,
            "comparison": comparison.model_dump(),
            "analysis_source": "gemini",
        }

    comparison_result = rule_based_scope_comparison(
        payload.original_requirements,
        payload.client_changes,
    )

    return {
        "success": True,
        "comparison": comparison_result,
        "analysis_source": "rule_based_fallback",
    }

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
        payload.request,
    )

    return {
        "original_request": payload.request,
        "requirements": [item.as_dict() for item in requirements],
        "clarification_questions": clarification_questions,
        "analysis_source": analysis_source,
        "risk_analysis": risk_analysis,
    }
@app.get("/workspace-access")
def verify_workspace_access(
    mode: str,
    current_user: dict[str, str] = Depends(get_current_user),
) -> dict[str, object]:
    """Verify that the authenticated user belongs to the selected workspace."""

    if mode not in ("single", "team"):
        raise HTTPException(
            status_code=400,
            detail="Invalid workspace mode.",
        )

    try:
        supabase = get_supabase()
        user_id = current_user["user_id"]

        membership = (
            supabase.table("team_members")
            .select("team_id,role")
            .eq("user_id", user_id)
            .limit(2)
            .execute()
        )

        memberships = membership.data or []

        if len(memberships) > 1:
            raise HTTPException(
                status_code=409,
                detail="Multiple team memberships found. Team selection is required.",
            )

        if mode == "single":
            if memberships:
                raise HTTPException(
                    status_code=403,
                    detail="This account belongs to a team. Please select Team Demo.",
                )

            return {
                "success": True,
                "workspace": "single",
                "message": "Personal workspace access verified.",
            }

        if not memberships:
            raise HTTPException(
                status_code=403,
                detail="This account is not a team member. Please select Single User.",
            )

        return {
            "success": True,
            "workspace": "team",
            "team_id": memberships[0]["team_id"],
            "user_role": memberships[0]["role"],
            "message": "Team workspace access verified.",
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Could not verify workspace access.",
        )


@app.post("/projects")
def save_project(
    payload: ProjectSaveRequest,
    current_user: dict[str, str] = Depends(get_current_user),
) -> dict[str, object]:
    """Save a personal or team project based on authenticated membership."""

    try:
        supabase = get_supabase()
        user_id = current_user["user_id"]

        membership = (
            supabase.table("team_members")
            .select("team_id,role")
            .eq("user_id", user_id)
            .limit(2)
            .execute()
        )

        team_id = None

        if membership.data:
            if len(membership.data) > 1:
                raise HTTPException(
                    status_code=409,
                    detail="Multiple team memberships found. Team selection is required.",
                )

            role = membership.data[0]["role"]

            if role != "owner":
                raise HTTPException(
                    status_code=403,
                    detail="Only team owners can create team projects.",
                )

            team_id = membership.data[0]["team_id"]

        project_data = {
            "name": payload.name,
            "original_request": payload.original_request,
            "analysis": payload.analysis,
            "owner_id": user_id,
            "team_id": team_id,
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
def list_projects(
    current_user: dict[str, str] = Depends(get_current_user),
) -> dict[str, object]:
    """List personal and team projects accessible to the user."""

    try:
        supabase = get_supabase()
        user_id = current_user["user_id"]

        personal = (
            supabase.table("projects")
            .select("id,name,created_at,updated_at,team_id")
            .eq("owner_id", user_id)
            .is_("team_id", "null")
            .execute()
        )

        memberships = (
            supabase.table("team_members")
            .select("team_id,role")
            .eq("user_id", user_id)
            .execute()
        )

        projects = list(personal.data or [])

        for membership in memberships.data or []:
            result = (
                supabase.table("projects")
                .select("id,name,created_at,updated_at,team_id")
                .eq("team_id", membership["team_id"])
                .execute()
            )

            for project in result.data or []:
                project["user_role"] = membership["role"]
                projects.append(project)

        projects.sort(
            key=lambda p: p.get("updated_at") or p.get("created_at") or "",
            reverse=True,
        )

        return {"success": True, "projects": projects}

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve projects.",
        )


@app.get("/projects/{project_id}")
def get_project(
    project_id: str,
    current_user: dict[str, str] = Depends(get_current_user),
) -> dict[str, object]:
    try:
        supabase = get_supabase()
        user_id = current_user["user_id"]

        # Verify that the user belongs to this project or its team.
        role = get_project_role(project_id, user_id)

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

        project = result.data[0]
        project["user_role"] = role

        return {
            "success": True,
            "project": project,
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
    current_user: dict[str, str] = Depends(get_current_user),
) -> dict[str, object]:
    try:
        supabase = get_supabase()
        user_id = current_user["user_id"]

        # Only project owners can edit project details.
        require_project_roles(project_id, user_id, ["owner"])

        updated_data = {
            "name": payload.name,
            "original_request": payload.original_request,
            "analysis": payload.analysis,
            "updated_at": datetime.now(timezone.utc).isoformat(),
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


@app.delete("/projects/{project_id}")
def delete_project(
    project_id: str,
    current_user: dict[str, str] = Depends(get_current_user),
):
    try:
        supabase = get_supabase()
        user_id = current_user["user_id"]

        # Only project owners can delete projects.
        require_project_roles(project_id, user_id, ["owner"])

        result = (
            supabase.table("projects")
            .delete()
            .eq("id", project_id)
            .execute()
        )

        if not result.data:
            raise HTTPException(
                status_code=404,
                detail="Project not found.",
            )

        return {
            "success": True,
            "message": "Project deleted successfully.",
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to delete the project.",
        )


@app.get("/projects/{project_id}/risk-mitigations")
def list_project_risk_mitigations(
    project_id: str,
    current_user: dict[str, str] = Depends(get_current_user),
) -> dict[str, object]:
    try:
        supabase = get_supabase()
        user_id = current_user["user_id"]

        require_project_roles(
            project_id, user_id, ["owner", "reviewer", "member"]
        )

        result = (
            supabase.table("project_risk_mitigations")
            .select("*")
            .eq("project_id", project_id)
            .order("updated_at", desc=True)
            .execute()
        )

        return {
            "success": True,
            "mitigations": result.data or [],
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve risk mitigations.",
        )


@app.put("/projects/{project_id}/risk-mitigations")
def save_project_risk_mitigation(
    project_id: str,
    payload: RiskMitigationRequest,
    current_user: dict[str, str] = Depends(get_current_user),
) -> dict[str, object]:
    try:
        supabase = get_supabase()
        user_id = current_user["user_id"]

        require_project_roles(
            project_id, user_id, ["owner", "member"]
        )

        mitigation_data = {
            "project_id": project_id,
            "risk_requirement": payload.risk_requirement,
            "risk_category": payload.risk_category,
            "status": payload.status,
            "assigned_to": payload.assigned_to,
            "mitigation_notes": payload.mitigation_notes,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

        result = (
            supabase.table("project_risk_mitigations")
            .upsert(
                mitigation_data,
                on_conflict="project_id,risk_requirement,risk_category",
            )
            .execute()
        )

        return {
            "success": True,
            "mitigation": result.data[0] if result.data else mitigation_data,
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to save risk mitigation.",
        )


@app.get("/projects/{project_id}/reviews")
def list_project_reviews(
    project_id: str,
    current_user: dict[str, str] = Depends(get_current_user),
) -> dict[str, object]:
    try:
        supabase = get_supabase()
        user_id = current_user["user_id"]

        require_project_roles(
            project_id, user_id, ["owner", "reviewer", "member"]
        )

        result = (
            supabase.table("project_reviews")
            .select("*")
            .eq("project_id", project_id)
            .execute()
        )

        return {
            "success": True,
            "reviews": result.data or [],
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve project reviews.",
        )


@app.post("/projects/{project_id}/reviews")
def create_project_review(
    project_id: str,
    payload: ReviewCreateRequest,
    current_user: dict[str, str] = Depends(get_current_user),
) -> dict[str, object]:
    try:
        supabase = get_supabase()
        user_id = current_user["user_id"]

        require_project_roles(
            project_id, user_id, ["owner", "reviewer"]
        )

        result = (
            supabase.table("project_reviews")
            .insert({
                "project_id": project_id,
                "reviewer_name": payload.reviewer_name,
                "comment": payload.comment,
                "category": payload.category,
"rating": payload.rating,
"priority": payload.priority,
"status": "Pending",
            })
            .execute()
        )

        if not result.data:
            raise HTTPException(
                status_code=500,
                detail="Review could not be saved.",
            )

        saved_review = result.data[0]

        supabase.table("review_activity").insert({
            "review_id": saved_review["id"],
            "project_id": project_id,
            "actor_name": current_user["actor_name"],
            "activity_type": "Review Submitted",
            "details": f"Submitted a {payload.category} review.",
        }).execute()

        return {
            "success": True,
            "review": saved_review,
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to create review.",
        )


@app.put("/projects/{project_id}/reviews/{review_id}")
def update_project_review(
    project_id: str,
    review_id: str,
    payload: ReviewUpdateRequest,
    current_user: dict[str, str] = Depends(get_current_user),
) -> dict[str, object]:
    try:
        supabase = get_supabase()
        user_id = current_user["user_id"]

        require_project_roles(
            project_id, user_id, ["owner", "reviewer"]
        )

        old_result = (
            supabase.table("project_reviews")
            .select("*")
            .eq("id", review_id)
            .eq("project_id", project_id)
            .execute()
        )

        if not old_result.data:
            raise HTTPException(
                status_code=404,
                detail="Review not found.",
            )

        old_review = old_result.data[0]

        update_data = {
            "reviewer_name": payload.reviewer_name,
            "comment": payload.comment,
            "status": payload.status,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

        if payload.category is not None:
            update_data["category"] = payload.category
        if payload.rating is not None:
            update_data["rating"] = payload.rating

        if payload.priority is not None:
            update_data["priority"] = payload.priority

        result = (
            supabase.table("project_reviews")
            .update(update_data)
            .eq("id", review_id)
            .eq("project_id", project_id)
            .select("*")
            .execute()
        )

        if not result.data:
            raise HTTPException(
                status_code=404,
                detail="Review not found.",
            )

        saved_review = result.data[0]

        status_changed = old_review["status"] != payload.status

        activity_type = (
            "Status Changed" if status_changed else "Review Updated"
        )

        details = (
            f"Status changed from {old_review['status']} "
            f"to {payload.status}."
            if status_changed
            else "Review details were updated."
        )

        supabase.table("review_activity").insert({
            "review_id": review_id,
            "project_id": project_id,
            "actor_name": payload.reviewer_name,
            "activity_type": activity_type,
            "details": details,
        }).execute()

        return {
            "success": True,
            "review": saved_review,
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to update review.",
        )

@app.delete("/projects/{project_id}/reviews/{review_id}")
def delete_project_review(
    project_id: str,
    review_id: str,
    current_user: dict[str, str] = Depends(get_current_user),
) -> dict[str, object]:
    try:
        supabase = get_supabase()
        user_id = current_user["user_id"]

        require_project_roles(project_id, user_id, ["owner"])

        result = (
            supabase.table("project_reviews")
            .delete()
            .eq("id", review_id)
            .eq("project_id", project_id)
            .execute()
        )

        if not result.data:
            raise HTTPException(
                status_code=404,
                detail="Review not found.",
            )

        return {
            "success": True,
            "message": "Review deleted successfully.",
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to delete review.",
        )

@app.get("/projects/{project_id}/reviews/{review_id}/action-items")
def list_review_action_items(
    project_id: str,
    review_id: str,
    current_user: dict[str, str] = Depends(get_current_user),
) -> dict[str, object]:
    try:
        supabase = get_supabase()
        user_id = current_user["user_id"]

        require_project_roles(
            project_id, user_id, ["owner", "reviewer", "member"]
        )

        review = (
            supabase.table("project_reviews")
            .select("id")
            .eq("id", review_id)
            .eq("project_id", project_id)
            .execute()
        )

        if not review.data:
            raise HTTPException(status_code=404, detail="Review not found.")

        result = (
            supabase.table("review_action_items")
            .select("*")
            .eq("review_id", review_id)
            .eq("project_id", project_id)
            .order("created_at", desc=True)
            .execute()
        )

        return {"success": True, "action_items": result.data or []}

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve action items.",
        )


@app.post("/projects/{project_id}/reviews/{review_id}/action-items")
def create_review_action_item(
    project_id: str,
    review_id: str,
    payload: ReviewActionItemCreateRequest,
    current_user: dict[str, str] = Depends(get_current_user),
) -> dict[str, object]:
    try:
        supabase = get_supabase()
        user_id = current_user["user_id"]

        require_project_roles(
            project_id, user_id, ["owner", "reviewer"]
        )

        review = (
            supabase.table("project_reviews")
            .select("id")
            .eq("id", review_id)
            .eq("project_id", project_id)
            .execute()
        )

        if not review.data:
            raise HTTPException(status_code=404, detail="Review not found.")

        item_data = {
            "review_id": review_id,
            "project_id": project_id,
            "title": payload.title,
            "assigned_to": payload.assigned_to,
            "due_date": payload.due_date,
            "status": "Open",
        }

        result = (
            supabase.table("review_action_items")
            .insert(item_data)
            .execute()
        )

        if not result.data:
            raise HTTPException(
                status_code=500,
                detail="Action item could not be saved.",
            )

        saved_item = result.data[0]

        supabase.table("review_activity").insert({
            "review_id": review_id,
            "project_id": project_id,
            "actor_name": current_user["actor_name"],
            "activity_type": "Action Item Created",
            "details": f"Created action item: {payload.title}",
        }).execute()

        return {"success": True, "action_item": saved_item}

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to create action item.",
        )
@app.put("/projects/{project_id}/reviews/{review_id}/action-items/{item_id}")
def update_review_action_item(
    project_id: str,
    review_id: str,
    item_id: str,
    payload: ReviewActionItemUpdateRequest,
    current_user: dict[str, str] = Depends(get_current_user),
) -> dict[str, object]:
    try:
        supabase = get_supabase()
        user_id = current_user["user_id"]

        require_project_roles(
            project_id, user_id, ["owner", "reviewer"]
        )

        update_data = {
            "title": payload.title,
            "assigned_to": payload.assigned_to,
            "status": payload.status,
            "due_date": payload.due_date,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

        result = (
            supabase.table("review_action_items")
            .update(update_data)
            .eq("id", item_id)
            .eq("review_id", review_id)
            .eq("project_id", project_id)
            .select("*")
            .execute()
        )

        if not result.data:
            raise HTTPException(
                status_code=404,
                detail="Action item not found.",
            )

        saved_item = result.data[0]

        supabase.table("review_activity").insert({
            "review_id": review_id,
            "project_id": project_id,
            "actor_name": current_user["actor_name"],
            "activity_type": "Action Item Updated",
            "details": f"Updated action item '{payload.title}' to {payload.status}.",
        }).execute()

        return {"success": True, "action_item": saved_item}

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to update action item.",
        )

@app.get("/projects/{project_id}/reviews/{review_id}/activity")
def list_review_activity(
    project_id: str,
    review_id: str,
    current_user: dict[str, str] = Depends(get_current_user),
) -> dict[str, object]:
    try:
        supabase = get_supabase()
        user_id = current_user["user_id"]

        require_project_roles(
            project_id, user_id, ["owner", "reviewer", "member"]
        )

        review = (
            supabase.table("project_reviews")
            .select("id")
            .eq("id", review_id)
            .eq("project_id", project_id)
            .execute()
        )

        if not review.data:
            raise HTTPException(
                status_code=404,
                detail="Review not found.",
            )

        result = (
            supabase.table("review_activity")
            .select("*")
            .eq("review_id", review_id)
            .eq("project_id", project_id)
            .order("created_at", desc=True)
            .execute()
        )

        return {
            "success": True,
            "activities": result.data or [],
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve review activity.",
        )
