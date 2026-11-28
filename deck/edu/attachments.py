"""题目附件：把 data URL 存到 static/question_files，返回可访问 URL。"""
import base64
import re
import uuid
from pathlib import Path

STATIC_DIR = Path(__file__).resolve().parents[1] / "web" / "static"
UPLOAD_DIR = STATIC_DIR / "question_files"
MAX_BYTES = 5 * 1024 * 1024
ALLOWED = {
    "image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp",
    "image/gif": ".gif", "application/pdf": ".pdf",
}
_DATA_URL = re.compile(r"^data:([\w/+.-]+);base64,([A-Za-z0-9+/=\s]+)$")


def save_attachment(data_url: str, name: str = "") -> dict:
    match = _DATA_URL.match((data_url or "").strip())
    if not match:
        raise ValueError("附件格式不对（要 data URL）")
    mime = match.group(1).lower()
    if mime not in ALLOWED:
        raise ValueError("只支持 PNG/JPEG/WebP/GIF/PDF")
    try:
        raw = base64.b64decode(match.group(2), validate=False)
    except Exception as exc:                         # noqa: BLE001
        raise ValueError("附件解析失败") from exc
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("附件为空或超过 5MB")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    filename = uuid.uuid4().hex + ALLOWED[mime]
    (UPLOAD_DIR / filename).write_bytes(raw)
    return {
        "url": f"/static/question_files/{filename}",
        "name": (name or filename)[:120],
        "type": "image" if mime.startswith("image/") else "file",
    }
