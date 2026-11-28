"""异步 AI 可疑率分析：学生提交后入线程池，教师端只读结果。"""
import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor

from . import ai_detect
from .store import get_store

log = logging.getLogger("codementor.ai_suspicion")
_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="ai-suspicion")


def _store():
    return get_store().init()


def _enabled() -> bool:
    # pytest 下不启后台线程，避免临时数据库被退出时的线程拖住
    return not os.environ.get("PYTEST_CURRENT_TEST")


def enqueue_attempt(attempt_id: int, code: str, exercise: dict,
                    elapsed_seconds: float | None = None) -> None:
    if not _enabled():
        return
    _executor.submit(_run_attempt, attempt_id, code, exercise, elapsed_seconds)


def enqueue_exam(assignment_id: int, user_id: int, index: int, code: str,
                 exercise: dict, elapsed_seconds: float | None = None) -> None:
    if not _enabled():
        return
    print(f"[ai-suspicion] enqueue exam={assignment_id} user={user_id} index={index}", flush=True)
    _executor.submit(_run_exam, assignment_id, user_id, index, code, exercise, elapsed_seconds)


def _run_attempt(attempt_id: int, code: str, exercise: dict, elapsed_seconds: float | None) -> None:
    try:
        heuristic = ai_detect.score_code(code, elapsed_seconds=elapsed_seconds)
        result = ai_detect.score_code_llm(code, exercise=exercise, heuristic=heuristic)
        _store().update_attempt_ai(attempt_id, float(result.get("score") or 0),
                                   json.dumps(result, ensure_ascii=False))
    except Exception:                                # noqa: BLE001
        log.exception("AI 可疑率分析失败 attempt=%s", attempt_id)


def _run_exam(assignment_id: int, user_id: int, index: int, code: str,
              exercise: dict, elapsed_seconds: float | None) -> None:
    import time
    started = time.time()
    print(f"[ai-suspicion] start exam={assignment_id} user={user_id} index={index}", flush=True)
    try:
        heuristic = ai_detect.score_code(code, elapsed_seconds=elapsed_seconds)
        result = ai_detect.score_code_llm(code, exercise=exercise, heuristic=heuristic)
        _store().update_exam_ai(assignment_id, user_id, index, result)
        print(f"[ai-suspicion] done exam={assignment_id} user={user_id} index={index} "
              f"in {time.time() - started:.1f}s method={result.get('method')}", flush=True)
    except Exception:                                # noqa: BLE001
        log.exception("AI 可疑率分析失败 exam=%s user=%s", assignment_id, user_id)
        try:
            _store().update_exam_ai(assignment_id, user_id, index, {
                "score": 0, "level": "low", "method": "rules", "ai_used": False,
                "reasons": ["AI 复核超时/失败，已退回规则分"], "ai_pending": False,
            })
        except Exception:                            # noqa: BLE001
            log.exception("AI 可疑率回退写回失败")
