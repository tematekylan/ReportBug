import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field, HttpUrl


class UserSyncRequest(BaseModel):
    email: EmailStr
    name: str | None = None
    image: str | None = None
    oauth_provider: str | None = None
    oauth_subject: str | None = None


class UserSyncResponse(BaseModel):
    user_id: uuid.UUID
    workspace_id: uuid.UUID
    access_token: str


class WorkspaceUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class ApiCredentialCreate(BaseModel):
    provider: str
    api_key: str
    default_model: str | None = None
    fallback_model: str | None = None


class ApiCredentialResponse(BaseModel):
    id: uuid.UUID
    provider: str
    default_model: str | None
    fallback_model: str | None
    is_active: bool
    has_key: bool = True

    model_config = {"from_attributes": True}


class ApiCredentialTest(BaseModel):
    provider: str
    api_key: str | None = None


class BugReportCreate(BaseModel):
    title: str
    source_type: str
    language: str | None = None
    raw_context: dict[str, Any] | None = None


class BugReportUpdate(BaseModel):
    title: str | None = None
    status: str | None = None


class BugReportResponse(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    source_type: str
    language: str | None
    raw_context: dict[str, Any] | None
    ai_analysis: dict[str, Any] | None
    ai_fix: dict[str, Any] | None
    confidence: float | None
    timeline_json: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AnalyzeRequest(BaseModel):
    provider: str | None = None
    model: str | None = None


class UrlScanRequest(BaseModel):
    url: HttpUrl


class UrlScanResponse(BaseModel):
    job_id: uuid.UUID
    status: str


class AnalysisJobResponse(BaseModel):
    id: uuid.UUID
    job_type: str
    status: str
    progress: int
    result_json: dict[str, Any] | None
    error_message: str | None
    bug_report_id: uuid.UUID | None

    model_config = {"from_attributes": True}


class CaptureIngestPayload(BaseModel):
    project_key: str
    events: list[dict[str, Any]]
    session: dict[str, Any] | None = None


class CaptureProjectCreate(BaseModel):
    name: str
    allowed_origins: list[str] | None = None


class CaptureProjectResponse(BaseModel):
    id: uuid.UUID
    name: str
    project_key: str
    allowed_origins: list[str] | None

    model_config = {"from_attributes": True}


class ForumPostCreate(BaseModel):
    title: str
    body: str
    tags: list[str] | None = None


class ForumPostResponse(BaseModel):
    id: uuid.UUID
    title: str
    body: str
    tags: list[str] | None
    upvotes: int
    user_id: uuid.UUID
    created_at: datetime
    author_name: str | None = None

    model_config = {"from_attributes": True}


class ForumCommentCreate(BaseModel):
    body: str
    parent_id: uuid.UUID | None = None


class ForumCommentResponse(BaseModel):
    id: uuid.UUID
    post_id: uuid.UUID
    body: str
    parent_id: uuid.UUID | None
    is_accepted: bool
    upvotes: int
    user_id: uuid.UUID
    created_at: datetime
    author_name: str | None = None

    model_config = {"from_attributes": True}


class AiUsageResponse(BaseModel):
    provider: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    operation: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DashboardStats(BaseModel):
    open_bugs: int
    scans_today: int
    total_tokens: int
