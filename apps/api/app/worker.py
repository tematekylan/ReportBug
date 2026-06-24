import uuid
from datetime import datetime, timezone

from arq import cron
from arq.connections import RedisSettings
from sqlalchemy import select

from app.config import settings
from app.database import async_session
from app.models import AnalysisJob, BugReport
from app.services.url_scanner import run_url_scan


async def run_url_scan_job(ctx, job_id: str, url: str):
    await run_url_scan_job_sync(job_id, url)


async def run_url_scan_job_sync(job_id: str, url: str, db=None):
    async def _run(session):
        job = await session.get(AnalysisJob, uuid.UUID(job_id))
        if not job:
            return
        try:
            job.status = "running"
            job.progress = 10
            await session.commit()

            result = await run_url_scan(url)
            job.progress = 90
            job.result_json = result
            job.status = "completed"
            job.progress = 100

            if job.bug_report_id:
                report = await session.get(BugReport, job.bug_report_id)
                if report:
                    ctx = report.raw_context or {}
                    ctx["scan_result"] = result
                    report.raw_context = ctx
                    report.status = "open"
                    if result.get("error"):
                        report.title = f"URL Scan failed: {url}"
                    else:
                        report.title = f"URL Scan: {result.get('title', url)}"

            await session.commit()
        except Exception as e:
            job.status = "failed"
            job.error_message = str(e)
            await session.commit()

    if db is not None:
        await _run(db)
    else:
        async with async_session() as session:
            await _run(session)


class WorkerSettings:
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    functions = [run_url_scan_job]
    cron_jobs = []
