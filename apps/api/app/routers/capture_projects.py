from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.deps import CurrentUser, DbSession
from app.models import CaptureProject, Workspace
from app.schemas import CaptureProjectCreate, CaptureProjectResponse
from app.security import generate_project_key

router = APIRouter(prefix="/capture-projects", tags=["capture"])


@router.get("", response_model=list[CaptureProjectResponse])
async def list_projects(user: CurrentUser, db: DbSession):
    result = await db.execute(select(Workspace).where(Workspace.owner_id == user.id).limit(1))
    ws = result.scalar_one_or_none()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")
    result = await db.execute(select(CaptureProject).where(CaptureProject.workspace_id == ws.id))
    return result.scalars().all()


@router.post("", response_model=CaptureProjectResponse)
async def create_project(body: CaptureProjectCreate, user: CurrentUser, db: DbSession):
    result = await db.execute(select(Workspace).where(Workspace.owner_id == user.id).limit(1))
    ws = result.scalar_one_or_none()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")
    project = CaptureProject(
        workspace_id=ws.id,
        name=body.name,
        project_key=generate_project_key(),
        allowed_origins=body.allowed_origins,
    )
    db.add(project)
    await db.flush()
    return project
