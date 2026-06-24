import io
import zipfile
from pathlib import Path
from typing import Any

from app.config import settings

ALLOWED_EXTENSIONS = {
    ".js", ".ts", ".tsx", ".jsx", ".py", ".go", ".php", ".java", ".kt",
    ".json", ".md", ".html", ".css", ".vue", ".rs",
}


def safe_extract_zip(data: bytes, dest: Path, max_files: int = 200) -> list[dict[str, Any]]:
    dest.mkdir(parents=True, exist_ok=True)
    files: list[dict[str, Any]] = []
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        if len(zf.namelist()) > max_files:
            raise ValueError(f"ZIP exceeds {max_files} files")
        for name in zf.namelist():
            if name.startswith("/") or ".." in name:
                continue
            if name.endswith("/"):
                continue
            ext = Path(name).suffix.lower()
            if ext not in ALLOWED_EXTENSIONS:
                continue
            target = (dest / name).resolve()
            if not str(target).startswith(str(dest.resolve())):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(name))
            try:
                content = target.read_text(encoding="utf-8", errors="replace")[:50000]
            except OSError:
                content = ""
            files.append({"path": name, "content": content, "extension": ext})
    return files


def get_upload_path(user_id: str, report_id: str) -> Path:
    base = Path(settings.upload_dir) / str(user_id) / str(report_id)
    base.mkdir(parents=True, exist_ok=True)
    return base
