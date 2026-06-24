import json
import re
from typing import Any

import httpx
from anthropic import AsyncAnthropic
from openai import AsyncOpenAI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AiUsageLog, ApiCredential
from app.security import decrypt_api_key

PROVIDER_MODELS = {
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-haiku-20241022",
    "google": "gemini-1.5-flash",
    "deepseek": "deepseek-chat",
    "kimi": "moonshot-v1-8k",
}

PROVIDER_BASE_URLS = {
    "deepseek": "https://api.deepseek.com",
    "kimi": "https://api.moonshot.cn/v1",
}


async def get_credential(
    db: AsyncSession, user_id: Any, provider: str
) -> tuple[str, str, str | None]:
    result = await db.execute(
        select(ApiCredential).where(
            ApiCredential.user_id == user_id,
            ApiCredential.provider == provider,
            ApiCredential.is_active.is_(True),
        )
    )
    cred = result.scalar_one_or_none()
    if not cred:
        raise ValueError(f"No active API key for provider: {provider}")
    model = cred.default_model or PROVIDER_MODELS.get(provider, "gpt-4o-mini")
    return decrypt_api_key(cred.encrypted_key), provider, model


async def log_usage(
    db: AsyncSession,
    user_id: Any,
    provider: str,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    operation: str,
) -> None:
    db.add(
        AiUsageLog(
            user_id=user_id,
            provider=provider,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            operation=operation,
        )
    )


async def test_connection(provider: str, api_key: str) -> dict[str, Any]:
    if provider == "anthropic":
        client = AsyncAnthropic(api_key=api_key)
        await client.messages.create(
            model="claude-3-5-haiku-20241022",
            max_tokens=10,
            messages=[{"role": "user", "content": "ping"}],
        )
        return {"ok": True, "message": "Connection successful"}
    base = PROVIDER_BASE_URLS.get(provider)
    client = AsyncOpenAI(api_key=api_key, base_url=base) if base else AsyncOpenAI(api_key=api_key)
    if provider == "google":
        async with httpx.AsyncClient() as http:
            r = await http.get(
                f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}",
                timeout=15,
            )
            r.raise_for_status()
        return {"ok": True, "message": "Connection successful"}
    await client.models.list()
    return {"ok": True, "message": "Connection successful"}


async def chat_completion(
    db: AsyncSession,
    user_id: Any,
    provider: str,
    system: str,
    user_message: str,
    model: str | None = None,
    operation: str = "analyze",
) -> tuple[str, int, int]:
    api_key, prov, default_model = await get_credential(db, user_id, provider)
    use_model = model or default_model

    if provider == "anthropic":
        client = AsyncAnthropic(api_key=api_key)
        resp = await client.messages.create(
            model=use_model,
            max_tokens=4096,
            system=system,
            messages=[{"role": "user", "content": user_message}],
        )
        text = resp.content[0].text if resp.content else ""
        pt = resp.usage.input_tokens if resp.usage else 0
        ct = resp.usage.output_tokens if resp.usage else 0
    else:
        base = PROVIDER_BASE_URLS.get(provider)
        client = AsyncOpenAI(api_key=api_key, base_url=base) if base else AsyncOpenAI(api_key=api_key)
        if provider == "google":
            use_model = use_model or "gemini-1.5-flash"
        resp = await client.chat.completions.create(
            model=use_model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user_message},
            ],
            response_format={"type": "json_object"},
        )
        text = resp.choices[0].message.content or ""
        pt = resp.usage.prompt_tokens if resp.usage else 0
        ct = resp.usage.completion_tokens if resp.usage else 0

    await log_usage(db, user_id, prov, use_model, pt, ct, operation)
    return text, pt, ct


def parse_ai_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    return json.loads(text)
