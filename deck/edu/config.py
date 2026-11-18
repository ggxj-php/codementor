"""教育域配置：全部从环境变量读，不落盘、不入库。"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# 开发默认：仓库内 .cache/edu.db（.gitignore 已忽略）
EDU_DB_PATH = os.environ.get("EDU_DB_PATH") or str(ROOT / ".cache" / "edu.db")

# sqlite | gaussdb
EDU_DB_BACKEND = (os.environ.get("EDU_DB_BACKEND") or "sqlite").strip().lower()

# 比赛环境：GaussDB 连接串放 DEW 或 ECS 环境（600），不要写进仓库
EDU_GAUSSDB_DSN = os.environ.get("EDU_GAUSSDB_DSN", "")

# local | functiongraph
EDU_JUDGE_BACKEND = (os.environ.get("EDU_JUDGE_BACKEND") or "local").strip().lower()

# FunctionGraph 判题函数（华为云）
EDU_JUDGE_FUNCTION_URN = os.environ.get("EDU_JUDGE_FUNCTION_URN", "")

# OBS（讲义/产物/评测报告）
EDU_OBS_BUCKET = os.environ.get("EDU_OBS_BUCKET", "")
EDU_OBS_ENDPOINT = os.environ.get("EDU_OBS_ENDPOINT", "")

# 判题限制（与设计文档一致）
JUDGE_TIME_LIMIT_MS = int(os.environ.get("EDU_JUDGE_TIME_LIMIT_MS") or "2000")
JUDGE_TOTAL_LIMIT_MS = int(os.environ.get("EDU_JUDGE_TOTAL_LIMIT_MS") or "20000")
JUDGE_MEMORY_MB = int(os.environ.get("EDU_JUDGE_MEMORY_MB") or "256")
JUDGE_MAX_CODE_BYTES = int(os.environ.get("EDU_JUDGE_MAX_CODE_BYTES") or "20480")
JUDGE_MAX_TESTS = int(os.environ.get("EDU_JUDGE_MAX_TESTS") or "20")

# 掌握度参数
MASTERY_ALPHA = float(os.environ.get("EDU_MASTERY_ALPHA") or "0.35")
MASTERY_HINT_PENALTY = float(os.environ.get("EDU_MASTERY_HINT_PENALTY") or "0.15")

# 演示班级（seed 用；生产可换）
DEMO_CLASS_ID = 1
DEMO_CLASS_NAME = os.environ.get("EDU_DEMO_CLASS_NAME") or "计科 2024-1"


def is_sqlite() -> bool:
    return EDU_DB_BACKEND == "sqlite"
