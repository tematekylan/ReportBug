import uuid

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.deps import CurrentUser, DbSession
from app.models import Workspace
from app.models import AnalysisJob, BugReport
from app.schemas import AnalysisJobResponse, UrlScanRequest, UrlScanResponse
from app.services.url_scanner import validate_url_ssrf

router = APIRouter(prefix="/scan", tags=["scan"])


@router.post("/url", response_model=UrlScanResponse)
async def scan_url(body: UrlScanRequest, user: CurrentUser, db: DbSession):
    url = str(body.url)
    try:
        validate_url_ssrf(url)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    result = await db.execute(select(Workspace).where(Workspace.owner_id == user.id).limit(1))
    workspace = result.scalar_one_or_none()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    report = BugReport(
        workspace_id=workspace.id,
        user_id=user.id,
        title=f"URL Scan: {url}",
        source_type="url",
        raw_context={"url": url},
        status="analyzing",
    )
    db.add(report)
    await db.flush()

    job = AnalysisJob(
        bug_report_id=report.id,
        workspace_id=workspace.id,
        job_type="url_scan",
        status="pending",
    )
    db.add(job)
    await db.flush()

    try:
        from arq import create_pool
        from arq.connections import RedisSettings
        from app.config import settings

        redis = await create_pool(RedisSettings.from_dsn(settings.redis_url))
        await redis.enqueue_job("run_url_scan_job", str(job.id), url)
        await redis.close()
    except Exception:
        from app.worker import run_url_scan_job_sync

        await run_url_scan_job_sync(str(job.id), url, db)
        await db.refresh(job)

    return UrlScanResponse(job_id=job.id, status=job.status)


@router.get("/jobs/{job_id}", response_model=AnalysisJobResponse)
async def get_job(job_id: uuid.UUID, user: CurrentUser, db: DbSession):
    result = await db.execute(select(Workspace).where(Workspace.owner_id == user.id).limit(1))
    workspace = result.scalar_one_or_none()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    result = await db.execute(
        select(AnalysisJob).where(AnalysisJob.id == job_id, AnalysisJob.workspace_id == workspace.id)
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job
