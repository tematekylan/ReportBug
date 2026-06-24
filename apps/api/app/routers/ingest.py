import uuid

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.models import BugReport, CaptureEvent, CaptureProject
from app.schemas import CaptureIngestPayload
from app.deps import DbSession

router = APIRouter(prefix="/ingest", tags=["ingest"])


@router.post("/capture")
async def ingest_capture(body: CaptureIngestPayload, db: DbSession):
    result = await db.execute(
        select(CaptureProject).where(CaptureProject.project_key == body.project_key)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Invalid project key")

    from app.models import Workspace

    ws = await db.get(Workspace, project.workspace_id)
    owner_id = ws.owner_id if ws else project.workspace_id
    route = body.session.get("route", "unknown") if body.session else "event"
    title = f"Capture session {route}"
    report = BugReport(
        workspace_id=project.workspace_id,
        user_id=owner_id,
        title=title[:500],
        source_type="capture",
        raw_context={"session": body.session, "events": body.events[:100]},
        status="open",
    )
    db.add(report)
    await db.flush()

    for evt in body.events[:200]:
        db.add(
            CaptureEvent(
                bug_report_id=report.id,
                event_type=evt.get("type", "log"),
                payload=evt,
            )
        )

    return {"report_id": str(report.id), "events_stored": min(len(body.events), 200)}
