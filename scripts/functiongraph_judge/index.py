"""FunctionGraph 判题函数（部署到华为云函数工作流）。

触发：同步调用，event 形如
    {"code": "...", "tests": [{"input": "...", "expected": "..."}],
     "time_limit_ms": 2000, "memory_mb": 256}

返回：
    {"verdict": "pass|fail|error", "passed": 1, "total": 3,
     "failed_cases": [...], "stdout": "...", "stderr": "...", "elapsed_ms": 120}

说明：函数本身在华为云隔离容器里运行，这里再用子进程 + rlimit 跑学生代码，
不联网、限制 CPU/内存/文件大小，输出截断。
"""
import json
import os
import resource
import subprocess
import sys
import tempfile
import time

MAX_CODE_BYTES = 20 * 1024
MAX_TESTS = 20
MAX_OUTPUT = 64 * 1024


def _strip(text):
    return (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()


def _preview(text, limit=160):
    text = (text or "").strip()
    return text if len(text) <= limit else text[:limit] + "…"


def _limits(memory_mb, time_ms):
    memory = max(64, int(memory_mb)) * 1024 * 1024
    try:
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    except (ValueError, OSError):
        pass
    cpu = max(1, int(time_ms / 1000) + 1)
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


def _run_case(path, tmp, test, time_ms, memory_mb):
    try:
        proc = subprocess.run(
            [sys.executable, "-I", path],
            input=(test.get("input") or "").encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=tmp,
            timeout=max(1, time_ms / 1000),
            preexec_fn=lambda: _limits(memory_mb, time_ms),
            env={"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": tmp,
                 "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"},
        )
    except subprocess.TimeoutExpired:
        return False, "", "超时", True
    stdout = proc.stdout.decode("utf-8", "replace")
    stderr = proc.stderr.decode("utf-8", "replace")
    if proc.returncode != 0:
        return False, stdout, stderr, True
    return _strip(stdout) == _strip(test.get("expected", "")), stdout, stderr, False


def handler(event, context):
    started = time.time()
    if isinstance(event, str):
        try:
            event = json.loads(event)
        except ValueError:
            return {"verdict": "error", "error": "事件不是合法 JSON"}
    event = event or {}
    code = event.get("code") or ""
    tests = event.get("tests") or []
    time_ms = int(event.get("time_limit_ms") or 2000)
    memory_mb = int(event.get("memory_mb") or 256)

    result = {"verdict": "error", "passed": 0, "total": len(tests),
              "failed_cases": [], "stdout": "", "stderr": "", "elapsed_ms": 0}
    if len(code.encode("utf-8")) > MAX_CODE_BYTES:
        result["error"] = "代码太长（超过 20KB）"
        return result
    if not tests:
        result["error"] = "没有测试用例"
        return result

    tmp = tempfile.mkdtemp(prefix="judge-")
    path = os.path.join(tmp, "main.py")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(code)
    had_error = False
    try:
        for index, test in enumerate(tests[:MAX_TESTS], start=1):
            ok, stdout, stderr, is_error = _run_case(path, tmp, test, time_ms, memory_mb)
            if stdout and len(result["stdout"]) < MAX_OUTPUT:
                result["stdout"] = (result["stdout"] + stdout)[:MAX_OUTPUT]
            if stderr and len(result["stderr"]) < MAX_OUTPUT:
                result["stderr"] = (result["stderr"] + stderr)[:MAX_OUTPUT]
            if is_error:
                had_error = True
                result["failed_cases"].append({
                    "index": index,
                    "reason": "运行超时" if stderr == "超时" else "运行错误",
                    "input": _preview(test.get("input")),
                    "stderr": _preview(stderr),
                })
            elif not ok:
                result["failed_cases"].append({
                    "index": index,
                    "reason": "输出不一致",
                    "input": _preview(test.get("input")),
                    "actual": _preview(stdout),
                })
            else:
                result["passed"] += 1
        result["verdict"] = "error" if had_error else (
            "pass" if result["passed"] == result["total"] else "fail")
    finally:
        try:
            for name in os.listdir(tmp):
                target = os.path.join(tmp, name)
                if os.path.isfile(target):
                    os.unlink(target)
            os.rmdir(tmp)
        except OSError:
            pass
        result["elapsed_ms"] = int((time.time() - started) * 1000)
    return result
