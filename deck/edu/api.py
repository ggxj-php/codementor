"""教育域 HTTP 接口：课程、题面、判题、提示、学情、教师看板。"""
import time

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from . import agents, config, judge, mastery
from .store import EduStore, get_store

router = APIRouter(prefix="/api/edu")

_STORE: EduStore | None = None


def store() -> EduStore:
    global _STORE
    if _STORE is None:
        _STORE = get_store().init()
    return _STORE


def set_store(value: EduStore | None) -> None:
    """测试注入用。"""
    global _STORE
    _STORE = value


def _user(request: Request) -> dict:
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="还没登录")
    return user


def _teacher(request: Request) -> dict:
    user = _user(request)
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="只有教师可以看这个")
    return user


def _attempt_dict(row: dict) -> dict:
    return {
        "id": row["id"],
        "exercise_id": row["exercise_id"],
        "verdict": row["verdict"],
        "score": row["score"],
        "failed_cases": row["failed_cases"],
        "error_class": row["error_class"],
        "judge_ms": row["judge_ms"],
        "hint_level": row["hint_level"],
        "duration_ms": row["duration_ms"],
        "created_at": row["created_at"],
    }


class RunRequest(BaseModel):
    exercise_id: int
    code: str = ""


class AttemptRequest(BaseModel):
    exercise_id: int
    code: str = ""
    answer: str = ""
    duration_ms: int = 0
    hint_level: int = 0


class HintRequest(BaseModel):
    exercise_id: int
    level: int = 1
    attempt_id: int | None = None


@router.get("/courses")
def list_courses(request: Request):
    return {"ok": True, "courses": store().list_courses(_user(request)["id"])}


@router.get("/courses/{course_id}/outline")
def course_outline(course_id: int, request: Request):
    outline = store().outline(course_id, _user(request)["id"])
    if not outline:
        raise HTTPException(status_code=404, detail="课程不存在")
    return {"ok": True, "course": outline}


@router.get("/exercises/{exercise_id}")
def get_exercise(exercise_id: int, request: Request):
    _user(request)
    exercise = store().get_exercise(exercise_id)
    if not exercise:
        raise HTTPException(status_code=404, detail="题目不存在")
    return {"ok": True, "exercise": exercise}


@router.post("/run")
def run_code(payload: RunRequest, request: Request):
    user = _user(request)
    exercise = store().get_exercise(payload.exercise_id)
    if not exercise:
        raise HTTPException(status_code=404, detail="题目不存在")
    if exercise["type"] != "code":
        raise HTTPException(status_code=400, detail="这道题不是编程题")
    tests = store().get_tests(payload.exercise_id, sample=True)
    if not tests:
        raise HTTPException(status_code=400, detail="这道题没有样例")
    result = judge.judge_code(payload.exercise_id, payload.code or "", tests)
    store().record_event(user["id"], "run", {"exercise_id": payload.exercise_id,
                                             "verdict": result.verdict})
    data = result.to_dict()
    data["tests"] = tests          # 样例可以给学生看
    return {"ok": True, "result": data}


def _grade_non_code(exercise: dict, submitted: str) -> tuple[str, float]:
    expected = (exercise.get("answer") or "").strip()
    got = (submitted or "").strip()
    if exercise.get("type") == "choice":
        ok = got.upper()[:1] == expected.upper()[:1] and bool(got)
    else:
        ok = got.lower() == expected.lower() and bool(got)
    return ("pass", 1.0) if ok else ("fail", 0.0)


@router.post("/attempts")
def submit_attempt(payload: AttemptRequest, request: Request):
    user = _user(request)
    exercise = store().get_exercise(payload.exercise_id, include_answer=True)
    if not exercise:
        raise HTTPException(status_code=404, detail="题目不存在")

    result: dict = {}
    diagnosis: dict = {}
    if exercise["type"] == "code":
        tests = store().get_tests(payload.exercise_id, sample=False) or store().get_tests(
            payload.exercise_id, sample=True)
        if not tests:
            raise HTTPException(status_code=400, detail="这道题没有测试用例")
        judged = judge.judge_code(payload.exercise_id, payload.code or "", tests)
        result = judged.to_dict()
        verdict = judged.verdict
        score = round(judged.passed / judged.total, 3) if judged.total else 0.0
        failed = len(judged.failed_cases)
        if verdict != "pass":
            diagnosis = agents.diagnose(exercise, result, {"answer": payload.code})
    elif exercise["type"] in ("choice", "fill"):
        verdict, score = _grade_non_code(exercise, payload.answer)
        verdict = "pass" if score == 1 else "fail"
        failed = 0 if verdict == "pass" else 1
        result = {"verdict": verdict, "passed": int(verdict == "pass"), "total": 1}
        diagnosis = {"verdict": verdict, "error_class": "" if verdict == "pass" else "概念混淆",
                     "evidence": "标准答案比对", "fix_hint": "" if verdict == "pass" else "回看讲义对应小节",
                     "kp_tags": exercise.get("kp_tags") or [], "confidence": 0.5}
    elif exercise["type"] == "analysis":
        verdict, score, failed = "submitted", 0.0, 0
        result = {"verdict": "submitted"}
        diagnosis = {"verdict": "submitted", "error_class": "",
                     "evidence": "综合题需要人工/AI 评分", "fix_hint": "对照评分要点自查",
                     "kp_tags": exercise.get("kp_tags") or [], "confidence": 0.3}
    else:
        raise HTTPException(status_code=400, detail="未知题型")

    attempt_id = store().create_attempt(
        user_id=user["id"],
        exercise_id=payload.exercise_id,
        answer=(payload.code or payload.answer or "")[: config.JUDGE_MAX_CODE_BYTES],
        verdict=verdict,
        score=score,
        failed_cases=failed,
        error_class=diagnosis.get("error_class") or "",
        judge_ms=result.get("elapsed_ms", 0) or 0,
        hint_level=max(0, min(3, payload.hint_level)),
        duration_ms=max(0, payload.duration_ms),
    )
    changes = mastery.apply_attempt(store(), user["id"], exercise, verdict,
                                    hint_level=payload.hint_level)
    store().record_event(user["id"], "submit", {
        "exercise_id": payload.exercise_id, "verdict": verdict,
        "error_class": diagnosis.get("error_class") or "",
    })
    return {
        "ok": True,
        "attempt_id": attempt_id,
        "verdict": verdict,
        "score": score,
        "failed_cases": failed,
        "judge": {k: result.get(k) for k in ("verdict", "passed", "total", "elapsed_ms", "error")},
        "error_class": diagnosis.get("error_class") or "",
        "evidence": diagnosis.get("evidence") or "",
        "fix_hint": diagnosis.get("fix_hint") or "",
        "mastery_delta": changes,
    }


@router.get("/attempts/{attempt_id}")
def get_attempt(attempt_id: int, request: Request):
    user = _user(request)
    row = store().get_attempt(attempt_id)
    if not row:
        raise HTTPException(status_code=404, detail="提交不存在")
    if row["user_id"] != user["id"] and not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="只能看自己的提交")
    exercise = store().get_exercise(row["exercise_id"])
    return {"ok": True, "attempt": _attempt_dict(row), "exercise": exercise}


@router.post("/hint")
def get_hint(payload: HintRequest, request: Request):
    user = _user(request)
    exercise = store().get_exercise(payload.exercise_id)
    if not exercise:
        raise HTTPException(status_code=404, detail="题目不存在")
    attempt = store().get_attempt(payload.attempt_id) if payload.attempt_id else None
    if attempt and attempt["user_id"] != user["id"]:
        attempt = None
    data = agents.hint(exercise, payload.level, attempt)
    store().record_event(user["id"], "hint", {"exercise_id": payload.exercise_id, "level": payload.level})
    return {"ok": True, **data}


@router.get("/me/profile")
def my_profile(request: Request):
    user = _user(request)
    attempts = store().list_attempts(user["id"], limit=20)
    total = len(attempts)
    passed = sum(1 for a in attempts if a["verdict"] == "pass")
    return {"ok": True, "mastery": store().get_mastery(user["id"]),
            "recent_attempts": [_attempt_dict(a) for a in attempts[:10]],
            "stats": {"attempts": total, "passed": passed}}


@router.get("/me/plan")
def my_plan(request: Request):
    user = _user(request)
    attempts = store().list_attempts(user["id"], limit=20)
    courses = store().list_courses(user["id"])
    if not courses:
        return {"ok": True, "plan": {"focus_kp": "", "next_exercises": [],
                                     "review_plan": "还没有课程数据", "rationale": ""}}
    outline = store().outline(courses[0]["id"], user["id"])
    exercises = []
    for chapter in outline.get("chapters", []):
        for item in chapter["exercises"]:
            exercises.append(item)
    plan = agents.make_plan(store().get_mastery(user["id"]), attempts, exercises)
    return {"ok": True, "plan": plan}


@router.get("/teacher/classes")
def teacher_classes(request: Request):
    user = _teacher(request)
    return {"ok": True, "classes": store().list_classes(user["id"])}


@router.get("/teacher/classes/{class_id}/overview")
def teacher_overview(class_id: int, request: Request):
    _teacher(request)
    data = store().class_overview(class_id)
    if not data:
        raise HTTPException(status_code=404, detail="班级不存在")
    return {"ok": True, "overview": data}


@router.get("/teacher/classes/{class_id}/heatmap")
def teacher_heatmap(class_id: int, request: Request):
    _teacher(request)
    data = store().class_heatmap(class_id)
    if not data:
        raise HTTPException(status_code=404, detail="班级不存在")
    return {"ok": True, "heatmap": data}


@router.get("/teacher/classes/{class_id}/students")
def teacher_students(class_id: int, request: Request):
    _teacher(request)
    return {"ok": True, "students": store().class_students(class_id)}


@router.get("/health")
def health(request: Request):
    _user(request)
    db_ok = False
    try:
        with store().conn() as conn:
            conn.execute("SELECT 1").fetchone()
        db_ok = True
    except Exception:                                # noqa: BLE001
        db_ok = False
    from .. import settings

    return {
        "ok": True,
        "checked_at": int(time.time()),
        "services": {
            "db": {"backend": config.EDU_DB_BACKEND, "ok": db_ok},
            "model": {"configured": bool(settings.chat_key()),
                      "base_url_set": bool(settings.chat_base_url()),
                      "model": settings.chat_model()},
            "obs": {"configured": bool(config.EDU_OBS_BUCKET)},
            "functiongraph": {"configured": bool(config.EDU_JUDGE_FUNCTION_URN),
                              "backend": config.EDU_JUDGE_BACKEND},
        },
    }
