import json
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.ai_providers import chat_completion, parse_ai_json
from app.services.static_scan import run_static_scan

PROMPTS_DIR = Path(__file__).resolve().parent.parent.parent / "prompts"

ANALYZE_SYSTEM = """You are ReportBug Assistant, an expert debugging AI for developers.
Analyze the provided context and respond ONLY with valid JSON matching this schema:
{
  "root_causes": ["string"],
  "explanation": "string",
  "suggested_steps": ["string"],
  "confidence": 0.0,
  "risks": ["string"],
  "timeline": [{"step": "string", "detail": "string"}]
}
Be precise. If context is insufficient, say so in explanation and lower confidence."""

FIX_SYSTEM = """You are ReportBug Assistant. Generate a fix based on analysis.
Respond ONLY with valid JSON:
{
  "patch": "unified diff or full fixed code block",
  "explanation": "string",
  "confidence": 0.0,
  "risks": ["string"],
  "rollback_instructions": "string",
  "alternatives": ["string"],
  "tests": ["string"]
}"""


def _build_context(raw: dict[str, Any] | None, code: str | None = None) -> str:
    parts = []
    if code:
        parts.append(f"## Source code\n```\n{code[:50000]}\n```")
    if raw:
        for key in ("stack_trace", "console_errors", "network_failures", "logs", "url", "scan_result"):
            if raw.get(key):
                parts.append(f"## {key}\n{json.dumps(raw[key], indent=2)[:15000]}")
    return "\n\n".join(parts) or "No context provided."


async def analyze_bug(
    db: AsyncSession,
    user_id: Any,
    raw_context: dict[str, Any] | None,
    provider: str,
    model: str | None = None,
) -> dict[str, Any]:
    code = (raw_context or {}).get("code", "")
    language = (raw_context or {}).get("language")
    static = run_static_scan(code, language) if code else []
    context = _build_context(raw_context, code)
    if static:
        context += f"\n\n## Static analysis findings\n{json.dumps(static, indent=2)}"

    text, _, _ = await chat_completion(
        db, user_id, provider, ANALYZE_SYSTEM, context, model, "analyze"
    )
    result = parse_ai_json(text)
    result["static_findings"] = static
    return result


async def generate_fix(
    db: AsyncSession,
    user_id: Any,
    raw_context: dict[str, Any] | None,
    analysis: dict[str, Any] | None,
    provider: str,
    model: str | None = None,
) -> dict[str, Any]:
    code = (raw_context or {}).get("code", "")
    prompt = _build_context(raw_context, code)
    if analysis:
        prompt += f"\n\n## Prior analysis\n{json.dumps(analysis, indent=2)[:10000]}"

    text, _, _ = await chat_completion(
        db, user_id, provider, FIX_SYSTEM, prompt, model, "generate_fix"
    )
    return parse_ai_json(text)
