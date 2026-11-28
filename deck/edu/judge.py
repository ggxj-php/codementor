"""代码判题：本地受限子进程（开发/回退）与 FunctionGraph（比赛环境）。

学生代码永远不进入主进程：本地走子进程 + rlimit，比赛环境走 FunctionGraph。
"""
import os
import resource
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field

from . import config


@dataclass
class JudgeResult:
    verdict: str = "error"          # pass / fail / error
    passed: int = 0
    total: int = 0
    failed_cases: list = field(default_factory=list)
    stdout: str = ""
    stderr: str = ""
    elapsed_ms: int = 0
    error: str = ""
    backend: str = "local"

    def to_dict(self) -> dict:
        return {
            "verdict": self.verdict,
            "passed": self.passed,
            "total": self.total,
            "failed_cases": self.failed_cases,
            "stdout": self.stdout[-4000:],
            "stderr": self.stderr[-4000:],
            "elapsed_ms": self.elapsed_ms,
            "error": self.error,
            "backend": self.backend,
        }


def _strip(text: str) -> str:
    return (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()


def _safe_preview(text: str, limit: int = 160) -> str:
    text = (text or "").strip()
    return text if len(text) <= limit else text[:limit] + "…"


class LocalJudge:
    """在临时目录里跑学生程序，逐用例喂 stdin、比 stdout。"""

    def __init__(self, time_limit_ms: int | None = None, memory_mb: int | None = None):
        self.time_limit_ms = time_limit_ms or config.JUDGE_TIME_LIMIT_MS
        self.memory_mb = memory_mb or config.JUDGE_MEMORY_MB

    def _limits(self):
        memory = self.memory_mb * 1024 * 1024
        try:
            resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
        except (ValueError, OSError):
            pass
        cpu = max(1, int(self.time_limit_ms / 1000) + 1)
        try:
            resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
        except (ValueError, OSError):
            pass
        try:
            resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
        except (ValueError, OSError):
            pass
        try:
            resource.setrlimit(resource.RLIMIT_NPROC, (32, 32))
        except (ValueError, OSError):
            pass

    def run(self, code: str, tests: list[dict]) -> JudgeResult:
        started = time.time()
        result = JudgeResult(total=len(tests), backend="local")
        had_error = False
        if len(code.encode("utf-8")) > config.JUDGE_MAX_CODE_BYTES:
            result.error = "代码太长（超过 20KB）"
            return result
        if not tests:
            result.error = "题目没有测试用例"
            return result
        tmp = tempfile.mkdtemp(prefix="codementor-judge-")
        path = os.path.join(tmp, "main.py")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(code)
        env = {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "PYTHONIOENCODING": "utf-8",
            "PYTHONDONTWRITEBYTECODE": "1",
            "HOME": tmp,
            "TMPDIR": tmp,
        }
        try:
            for index, case in enumerate(tests[: config.JUDGE_MAX_TESTS], start=1):
                try:
                    proc = subprocess.run(
                        [sys.executable, "-I", path],
                        input=(case.get("input") or "").encode("utf-8"),
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        cwd=tmp,
                        env=env,
                        timeout=max(1, self.time_limit_ms / 1000),
                        preexec_fn=self._limits,
                    )
                except subprocess.TimeoutExpired:
                    result.failed_cases.append({
                        "index": index,
                        "reason": f"超时（>{self.time_limit_ms}ms）",
                        "input": _safe_preview(case.get("input")),
                    })
                    had_error = True
                    result.stderr = result.stderr or "运行超时"
                    continue
                stdout = proc.stdout.decode("utf-8", "replace")
                stderr = proc.stderr.decode("utf-8", "replace")
                result.stdout = result.stdout or stdout
                if stderr:
                    result.stderr = result.stderr or stderr
                if proc.returncode != 0:
                    result.failed_cases.append({
                        "index": index,
                        "reason": "运行时错误" if "Error" not in stderr else "程序报错",
                        "input": _safe_preview(case.get("input")),
                        "stderr": _safe_preview(stderr),
                    })
                    had_error = True
                    continue
                if _strip(stdout) == _strip(case.get("expected", "")):
                    result.passed += 1
                else:
                    result.failed_cases.append({
                        "index": index,
                        "reason": "输出不一致",
                        "input": _safe_preview(case.get("input")),
                        "actual": _safe_preview(stdout),
                    })
            result.verdict = "error" if had_error else (
                "pass" if result.passed == result.total else "fail")
        finally:
            try:
                for name in os.listdir(tmp):
                    target = os.path.join(tmp, name)
                    if os.path.isfile(target):
                        os.unlink(target)
                os.rmdir(tmp)
            except OSError:
                pass
            result.elapsed_ms = int((time.time() - started) * 1000)
        return result


def functiongraph_available() -> bool:
    return bool(config.EDU_JUDGE_FUNCTION_URN)


def judge_code(exercise_id: int, code: str, tests: list[dict]) -> JudgeResult:
    """按配置选后端；FunctionGraph 未配置时回退本地受限子进程。"""
    if config.EDU_JUDGE_BACKEND == "functiongraph" and functiongraph_available():
        try:
            from .cloud import invoke_judge_function

            return invoke_judge_function(exercise_id, code, tests)
        except Exception as exc:                      # noqa: BLE001
            result = LocalJudge().run(code, tests)
            result.error = f"FunctionGraph 调用失败，已回退本地判题：{exc}"
            result.backend = "local-fallback"
            return result
    return LocalJudge().run(code, tests)
