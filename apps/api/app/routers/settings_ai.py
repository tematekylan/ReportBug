from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select

from app.deps import CurrentUser, DbSession
from app.models import AiUsageLog, ApiCredential
from app.schemas import (
    AiUsageResponse,
    ApiCredentialCreate,
    ApiCredentialResponse,
    ApiCredentialTest,
)
from app.security import encrypt_api_key
from app.services.ai_providers import test_connection

router = APIRouter(prefix="/settings/ai", tags=["settings-ai"])

PROVIDERS = ["openai", "anthropic", "google", "deepseek", "kimi"]


@router.get("/providers")
async def list_providers():
    return {"providers": PROVIDERS}


@router.get("/credentials", response_model=list[ApiCredentialResponse])
async def list_credentials(user: CurrentUser, db: DbSession):
    result = await db.execute(select(ApiCredential).where(ApiCredential.user_id == user.id))
    return result.scalars().all()


@router.post("/credentials", response_model=ApiCredentialResponse)
async def create_credential(body: ApiCredentialCreate, user: CurrentUser, db: DbSession):
    if body.provider not in PROVIDERS:
        raise HTTPException(status_code=400, detail="Unknown provider")
    result = await db.execute(
        select(ApiCredential).where(
            ApiCredential.user_id == user.id, ApiCredential.provider == body.provider
        )
    )
    existing = result.scalar_one_or_none()
    encrypted = encrypt_api_key(body.api_key)
    if existing:
        existing.encrypted_key = encrypted
        existing.default_model = body.default_model
        existing.fallback_model = body.fallback_model
        existing.is_active = True
        cred = existing
    else:
        cred = ApiCredential(
            user_id=user.id,
            provider=body.provider,
            encrypted_key=encrypted,
            default_model=body.default_model,
            fallback_model=body.fallback_model,
        )
        db.add(cred)
    await db.flush()
    return cred


@router.delete("/credentials/{credential_id}")
async def delete_credential(credential_id: str, user: CurrentUser, db: DbSession):
    import uuid

    result = await db.execute(
        select(ApiCredential).where(
            ApiCredential.id == uuid.UUID(credential_id), ApiCredential.user_id == user.id
        )
    )
    cred = result.scalar_one_or_none()
    if not cred:
        raise HTTPException(status_code=404, detail="Not found")
    await db.delete(cred)
    return {"ok": True}


@router.post("/test")
async def test_api_connection(body: ApiCredentialTest, user: CurrentUser, db: DbSession):
    api_key = body.api_key
    if not api_key:
        from app.services.ai_providers import get_credential

        api_key, _, _ = await get_credential(db, user.id, body.provider)
    try:
        return await test_connection(body.provider, api_key)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.get("/usage", response_model=list[AiUsageResponse])
async def get_usage(user: CurrentUser, db: DbSession, days: int = 30):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    result = await db.execute(
        select(AiUsageLog)
        .where(AiUsageLog.user_id == user.id, AiUsageLog.created_at >= since)
        .order_by(AiUsageLog.created_at.desc())
        .limit(100)
    )
    return result.scalars().all()


@router.get("/usage/summary")
async def usage_summary(user: CurrentUser, db: DbSession):
    since = datetime.now(timezone.utc) - timedelta(days=30)
    result = await db.execute(
        select(
            AiUsageLog.provider,
            func.sum(AiUsageLog.prompt_tokens + AiUsageLog.completion_tokens).label("tokens"),
        )
        .where(AiUsageLog.user_id == user.id, AiUsageLog.created_at >= since)
        .group_by(AiUsageLog.provider)
    )
    return [{"provider": r[0], "tokens": int(r[1] or 0)} for r in result.all()]
