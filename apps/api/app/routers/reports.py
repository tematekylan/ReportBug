import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, File, HTTPException, UploadFile
from sqlalchemy import func, select

from app.deps import CurrentUser, DbSession
from app.models import AnalysisJob, BugReport, Workspace
from app.schemas import (
    AnalyzeRequest,
    BugReportCreate,
    BugReportResponse,
    BugReportUpdate,
    DashboardStats,
)
from app.services.assistant import analyze_bug, generate_fix
from app.services.upload import get_upload_path, safe_extract_zip

router = APIRouter(prefix="/reports", tags=["reports"])


async def _get_workspace(db, user) -> Workspace:
    result = await db.execute(select(Workspace).where(Workspace.owner_id == user.id).limit(1))
    workspace = result.scalar_one_or_none()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    return workspace


@router.get("/stats", response_model=DashboardStats)
async def dashboard_stats(user: CurrentUser, db: DbSession):
    ws = await _get_workspace(db, user)
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    open_r = await db.execute(
        select(func.count()).select_from(BugReport).where(
            BugReport.workspace_id == ws.id, BugReport.status.in_(["open", "analyzing"])
        )
    )
    scans_r = await db.execute(
        select(func.count()).select_from(AnalysisJob).where(
            AnalysisJob.workspace_id == ws.id, AnalysisJob.created_at >= today
        )
    )
    from app.models import AiUsageLog

    tokens_r = await db.execute(
        select(func.sum(AiUsageLog.prompt_tokens + AiUsageLog.completion_tokens)).where(
            AiUsageLog.user_id == user.id
        )
    )
    return DashboardStats(
        open_bugs=open_r.scalar() or 0,
        scans_today=scans_r.scalar() or 0,
        total_tokens=int(tokens_r.scalar() or 0),
    )


@router.get("", response_model=list[BugReportResponse])
async def list_reports(
    user: CurrentUser, db: DbSession, status: str | None = None, source_type: str | None = None
):
    ws = await _get_workspace(db, user)
    q = select(BugReport).where(BugReport.workspace_id == ws.id).order_by(BugReport.created_at.desc())
    if status:
        q = q.where(BugReport.status == status)
    if source_type:
        q = q.where(BugReport.source_type == source_type)
    result = await db.execute(q.limit(100))
    return result.scalars().all()


@router.post("", response_model=BugReportResponse)
async def create_report(body: BugReportCreate, user: CurrentUser, db: DbSession):
    ws = await _get_workspace(db, user)
    report = BugReport(
        workspace_id=ws.id,
        user_id=user.id,
        title=body.title,
        source_type=body.source_type,
        language=body.language,
        raw_context=body.raw_context,
        status="open",
    )
    db.add(report)
    await db.flush()
    return report


@router.get("/{report_id}", response_model=BugReportResponse)
async def get_report(report_id: uuid.UUID, user: CurrentUser, db: DbSession):
    ws = await _get_workspace(db, user)
    result = await db.execute(
        select(BugReport).where(BugReport.id == report_id, BugReport.workspace_id == ws.id)
    )
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    return report


@router.patch("/{report_id}", response_model=BugReportResponse)
async def update_report(
    report_id: uuid.UUID, body: BugReportUpdate, user: CurrentUser, db: DbSession
):
    ws = await _get_workspace(db, user)
    result = await db.execute(
        select(BugReport).where(BugReport.id == report_id, BugReport.workspace_id == ws.id)
    )
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    if body.title:
        report.title = body.title
    if body.status:
        report.status = body.status
    return report


@router.post("/{report_id}/analyze", response_model=BugReportResponse)
async def analyze_report(
    report_id: uuid.UUID, body: AnalyzeRequest, user: CurrentUser, db: DbSession
):
    ws = await _get_workspace(db, user)
    result = await db.execute(
        select(BugReport).where(BugReport.id == report_id, BugReport.workspace_id == ws.id)
    )
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    provider = body.provider or "openai"
    report.status = "analyzing"
    try:
        analysis = await analyze_bug(db, user.id, report.raw_context, provider, body.model)
        report.ai_analysis = analysis
        report.confidence = analysis.get("confidence")
        report.timeline_json = {"steps": analysis.get("timeline", [])}
        report.status = "open"
    except Exception as e:
        report.status = "open"
        raise HTTPException(status_code=400, detail=str(e)) from e
    return report


@router.post("/{report_id}/generate-fix", response_model=BugReportResponse)
async def fix_report(
    report_id: uuid.UUID, body: AnalyzeRequest, user: CurrentUser, db: DbSession
):
    ws = await _get_workspace(db, user)
    result = await db.execute(
        select(BugReport).where(BugReport.id == report_id, BugReport.workspace_id == ws.id)
    )
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    provider = body.provider or "openai"
    try:
        fix = await generate_fix(
            db, user.id, report.raw_context, report.ai_analysis, provider, body.model
        )
        report.ai_fix = fix
        report.confidence = fix.get("confidence", report.confidence)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return report


@router.post("/{report_id}/upload")
async def upload_files(
    report_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    file: UploadFile = File(...),
):
    from app.config import settings

    ws = await _get_workspace(db, user)
    result = await db.execute(
        select(BugReport).where(BugReport.id == report_id, BugReport.workspace_id == ws.id)
    )
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    data = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise HTTPException(status_code=400, detail="File too large")

    dest = get_upload_path(str(user.id), str(report_id))
    files_meta = []

    if file.filename and file.filename.endswith(".zip"):
        files_meta = safe_extract_zip(data, dest)
    else:
        path = dest / (file.filename or "upload.txt")
        path.write_bytes(data)
        content = path.read_text(encoding="utf-8", errors="replace")[:50000]
        files_meta = [{"path": file.filename, "content": content}]

    ctx = report.raw_context or {}
    ctx["uploaded_files"] = files_meta
    if files_meta:
        ctx["code"] = files_meta[0].get("content", "")
    report.raw_context = ctx
    report.source_type = "upload"
    return {"files": len(files_meta), "report_id": str(report.id)}
