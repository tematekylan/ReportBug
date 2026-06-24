import re
from typing import Any

SECRET_PATTERNS = [
    (r"AKIA[0-9A-Z]{16}", "Possible AWS access key"),
    (r"sk-[a-zA-Z0-9]{20,}", "Possible OpenAI API key"),
    (r"ghp_[a-zA-Z0-9]{36}", "Possible GitHub token"),
    (r"(?i)(api[_-]?key|secret|password)\s*=\s*['\"][^'\"]+['\"]", "Hardcoded secret"),
]


def run_static_scan(code: str, language: str | None) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    lines = code.splitlines()

    for i, line in enumerate(lines, 1):
        for pattern, msg in SECRET_PATTERNS:
            if re.search(pattern, line):
                findings.append({"line": i, "severity": "high", "message": msg})

    if language in ("javascript", "typescript", "javascriptreact", "typescriptreact"):
        if re.search(r"console\.(log|debug)\(", code):
            findings.append({"line": 0, "severity": "low", "message": "Console statements found"})
        if "useEffect" in code and "[]" not in code and "deps" not in code.lower():
            findings.append(
                {"line": 0, "severity": "medium", "message": "useEffect may be missing dependency array"}
            )

    if language == "python":
        if re.search(r"except\s*:", code):
            findings.append({"line": 0, "severity": "medium", "message": "Bare except clause detected"})

    return findings[:20]
