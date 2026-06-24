from fastapi import APIRouter, Header, HTTPException, status
from sqlalchemy import select

from app.deps import CurrentUser, DbSession
from app.models import User, Workspace
from app.schemas import UserSyncRequest, UserSyncResponse, WorkspaceUpdate
from app.security import create_access_token

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/sync", response_model=UserSyncResponse)
async def sync_user(
    body: UserSyncRequest,
    db: DbSession,
    x_internal_secret: str | None = Header(None, alias="X-Internal-Secret"),
):
    from app.config import settings

    if x_internal_secret != settings.internal_api_secret:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()
    if not user:
        user = User(
            email=body.email,
            name=body.name,
            image=body.image,
            oauth_provider=body.oauth_provider,
            oauth_subject=body.oauth_subject,
        )
        db.add(user)
        await db.flush()
        workspace = Workspace(name=f"{body.name or body.email}'s Workspace", owner_id=user.id)
        db.add(workspace)
        await db.flush()
    else:
        user.name = body.name or user.name
        user.image = body.image or user.image
        user.oauth_provider = body.oauth_provider or user.oauth_provider
        user.oauth_subject = body.oauth_subject or user.oauth_subject
        result = await db.execute(select(Workspace).where(Workspace.owner_id == user.id).limit(1))
        workspace = result.scalar_one()
        if not workspace:
            workspace = Workspace(name=f"{body.name or body.email}'s Workspace", owner_id=user.id)
            db.add(workspace)
            await db.flush()

    token = create_access_token(str(user.id), user.email)
    return UserSyncResponse(user_id=user.id, workspace_id=workspace.id, access_token=token)


@router.get("/me")
async def get_me(user: CurrentUser, db: DbSession):
    result = await db.execute(select(Workspace).where(Workspace.owner_id == user.id).limit(1))
    workspace = result.scalar_one_or_none()
    return {
        "id": str(user.id),
        "email": user.email,
        "name": user.name,
        "image": user.image,
        "theme": user.theme,
        "workspace_id": str(workspace.id) if workspace else None,
        "workspace_name": workspace.name if workspace else None,
    }


@router.patch("/workspace")
async def update_workspace(body: WorkspaceUpdate, user: CurrentUser, db: DbSession):
    result = await db.execute(select(Workspace).where(Workspace.owner_id == user.id).limit(1))
    workspace = result.scalar_one_or_none()
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")
    workspace.name = body.name
    return {"id": str(workspace.id), "name": workspace.name}
