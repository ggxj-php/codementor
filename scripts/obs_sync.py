#!/usr/bin/env python3
"""把讲义、架构图、评测报告、数据库备份同步到 OBS。

用法（在仓库根目录，环境变量里要有 HUAWEI_AK/SK 和 EDU_OBS_BUCKET）：
    python scripts/obs_sync.py
"""
import json
import os
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from deck.edu import cloud  # noqa: E402


def upload_file(local: Path, key: str, content_type: str = "application/octet-stream"):
    cloud.obs_put_bytes(key, local.read_bytes(), content_type)
    print(f"uploaded {key} ({local.stat().st_size} bytes)")


def backup_sqlite(path: Path, key_prefix: str):
    if not path.exists():
        print(f"skip missing db {path}")
        return
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        src = sqlite3.connect(str(path))
        dst = sqlite3.connect(str(tmp_path))
        with dst:
            src.backup(dst)
        src.close()
        dst.close()
        cloud.obs_put_bytes(key_prefix + path.name, tmp_path.read_bytes(),
                            "application/octet-stream")
        print(f"uploaded {key_prefix + path.name} ({tmp_path.stat().st_size} bytes)")
    finally:
        tmp_path.unlink(missing_ok=True)


def main():
    stamp = time.strftime("%Y-%m-%d")
    knowledge = ROOT / "knowledge" / "ds-tree" / "lecture.md"
    if knowledge.exists():
        upload_file(knowledge, f"knowledge/ds-tree/{stamp}-lecture.md", "text/markdown; charset=utf-8")
    arch = ROOT / "docs" / "design" / "architecture.png"
    if arch.exists():
        upload_file(arch, f"artifacts/architecture-{stamp}.png", "image/png")
    eval_dir = ROOT / "eval" / "results"
    if eval_dir.is_dir():
        for item in eval_dir.glob("*.json"):
            upload_file(item, f"eval/{stamp}/{item.name}", "application/json")
    backup_sqlite(ROOT / ".cache" / "taffy.db", f"backups/{stamp}/")
    backup_sqlite(ROOT / ".cache" / "edu.db", f"backups/{stamp}/")
    manifest = {
        "project": "CodeMentor",
        "uploaded_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "bucket": os.environ.get("EDU_OBS_BUCKET", ""),
        "files": ["knowledge/", "artifacts/", "eval/", "backups/"],
    }
    cloud.obs_put_text("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2),
                       "application/json")
    print("manifest.json uploaded")


if __name__ == "__main__":
    main()
