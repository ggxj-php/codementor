"""教育域 HTTP 接口：课程、题面、判题、提示、学情、教师看板。"""
import json
import re
import time

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from . import agents, ai_detect, ai_jobs, attachments, cloud, config, judge, mastery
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


def _user_optional(request: Request) -> dict | None:
    return getattr(request.state, "user", None)


def _teacher(request: Request) -> dict:
    user = _user(request)
    role = user.get("role") or ("admin" if user.get("is_admin") else "student")
    approved = (user.get("approval_status") or "approved") == "approved"
    if not (user.get("is_admin") or (role == "teacher" and approved)):
        raise HTTPException(status_code=403, detail="只有教师可以看这个")
    return user


def _manage_course(user: dict, course_id: int) -> None:
    if not store().can_manage_course(user["id"], course_id, is_admin=bool(user.get("is_admin"))):
        raise HTTPException(status_code=403, detail="只能管理自己创建的课程")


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
        "title": row.get("title", ""),
        "type": row.get("type", ""),
    }


class RunRequest(BaseModel):
    exercise_id: int
    code: str = ""


class DebugCodeRequest(BaseModel):
    code: str = ""
    input: str = ""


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


class ClassCreateRequest(BaseModel):
    name: str
    course_id: int = 1
    term: str = ""
    description: str = ""


class ClassJoinRequest(BaseModel):
    code: str


class AssignmentCreateRequest(BaseModel):
    title: str
    exercise_ids: list[int] = []
    due_at: float | None = None
    description: str = ""
    questions: list[dict] = []
    kind: str = "homework"
    duration_minutes: int = 0
    start_at: float | None = None
    ai_grade: bool = False
    ai_strictness: int = 3
    no_paste: bool = False
    warn_switch: bool = False
    switch_limit: int = 0


class AssignmentUpdateRequest(BaseModel):
    title: str
    kind: str = "homework"
    due_at: float | None = None
    duration_minutes: int = 0
    description: str = ""
    ai_grade: bool = False
    ai_strictness: int = 3
    no_paste: bool = False
    warn_switch: bool = False
    switch_limit: int = 0


class ExamSubmitRequest(BaseModel):
    answers: list[str] = []
    forced_reason: str = ""


class ManualGradeItem(BaseModel):
    index: int
    score: float
    feedback: str = ""


class ManualGradeRequest(BaseModel):
    grades: list[ManualGradeItem] = []


class AssignmentSubmitRequest(BaseModel):
    answers: list[str] = []


class CourseCreateRequest(BaseModel):
    name: str
    description: str = ""
    kb_prefix: str = ""


class ChapterCreateRequest(BaseModel):
    course_id: int
    title: str
    order_no: int = 0
    kp_tags: list[str] = []


class GenerateQuestionRequest(BaseModel):
    topic: str
    chapter_id: int | None = None
    type: str = "code"
    difficulty: int = 2
    mode: str = "original"
    language: str = "python"


class ExerciseCreateRequest(BaseModel):
    chapter_id: int
    type: str
    title: str
    stem: str
    options: list[str] = []
    answer: str = ""
    starter_code: str = ""
    explanation: str = ""
    difficulty: int = 2
    kp_tags: list[str] = []
    source_ref: str = ""
    sample_tests: list[dict] = []
    hidden_tests: list[dict] = []
    attachment_data: str = ""
    attachment_name: str = ""
    language: str = "python"
    is_public: bool = True


@router.get("/courses")
def list_courses(request: Request):
    user = _user(request)
    return {"ok": True, "courses": store().list_courses(user["id"])}


@router.get("/courses/{course_id}/outline")
def course_outline(course_id: int, request: Request):
    user = _user(request)
    if not store().can_access_course(user["id"], course_id):
        raise HTTPException(status_code=403, detail="你还没有加入这门课的班级，先去班级页加入")
    outline = store().outline(course_id, user["id"],
                              include_private=bool(user.get("is_admin")))
    if not outline:
        raise HTTPException(status_code=404, detail="课程不存在")
    return {"ok": True, "course": outline}


@router.get("/exercises/{exercise_id}")
def get_exercise(exercise_id: int, request: Request):
    user = _user(request)
    if not store().can_access_exercise(user["id"], exercise_id):
        raise HTTPException(status_code=403, detail="你还没有加入这门课的班级，先去班级页加入")
    exercise = store().get_exercise(exercise_id)
    if exercise and not exercise.get("is_public") and not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="这道题暂未公开，等老师发布")
    if not exercise:
        raise HTTPException(status_code=404, detail="题目不存在")
    exercise.update(store().adjacent_exercises(exercise_id))
    return {"ok": True, "exercise": exercise}


@router.post("/run")
def run_code(payload: RunRequest, request: Request):
    user = _user(request)
    if not store().can_access_exercise(user["id"], payload.exercise_id):
        raise HTTPException(status_code=403, detail="先加入这门课的班级")
    exercise = store().get_exercise(payload.exercise_id)
    if exercise and not exercise.get("is_public") and not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="这道题暂未公开")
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


def _letters(value: str) -> list:
    return sorted(set(re.findall(r"[A-Z]", (value or "").upper())))


def _grade_non_code(exercise: dict, submitted: str) -> tuple[str, float]:
    expected = (exercise.get("answer") or "").strip()
    got = (submitted or "").strip()
    if exercise.get("type") == "choice":
        ok = got.upper()[:1] == expected.upper()[:1] and bool(got)
    elif exercise.get("type") == "multi":
        ok = bool(got) and _letters(got) == _letters(expected)
    else:
        ok = got.lower() == expected.lower() and bool(got)
    return ("pass", 1.0) if ok else ("fail", 0.0)


@router.post("/exercises/{exercise_id}/debug")
def debug_code(exercise_id: int, payload: DebugCodeRequest, request: Request):
    user = _user(request)
    if not store().can_access_exercise(user["id"], exercise_id):
        raise HTTPException(status_code=403, detail="先加入这门课的班级")
    exercise = store().get_exercise(exercise_id)
    if not exercise or exercise.get("type") != "code":
        raise HTTPException(status_code=400, detail="只有编程题可以调试")
    if not exercise.get("is_public") and not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="这道题暂未公开")
    code = payload.code or ""
    if not code.strip():
        raise HTTPException(status_code=400, detail="先写点代码")
    judgment = judge.judge_code(
        exercise_id, code,
        [{"input": payload.input or "", "expected": "__debug_expected_never_matches__"}],
    )
    return {"ok": True, "stdout": judgment.stdout, "stderr": judgment.stderr,
            "error": judgment.error, "elapsed_ms": judgment.elapsed_ms,
            "verdict": judgment.verdict}


@router.post("/attempts")
def submit_attempt(payload: AttemptRequest, request: Request):
    user = _user(request)
    if not store().can_access_exercise(user["id"], payload.exercise_id):
        raise HTTPException(status_code=403, detail="先加入这门课的班级")
    exercise = store().get_exercise(payload.exercise_id, include_answer=True)
    if exercise and not exercise.get("is_public") and not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="这道题暂未公开")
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
    elif exercise["type"] in ("choice", "multi", "fill"):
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

    suspicion = ai_detect.score_code(payload.code or "", elapsed_seconds=payload.duration_ms / 1000)         if exercise["type"] == "code" else {}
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
        ai_suspicion=float(suspicion.get("score") or 0),
        ai_suspicion_detail=json.dumps(suspicion, ensure_ascii=False) if suspicion else "",
    )
    if exercise["type"] == "code":
        ai_jobs.enqueue_attempt(attempt_id, payload.code or "", exercise,
                                elapsed_seconds=payload.duration_ms / 1000)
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
    if not store().can_access_exercise(user["id"], payload.exercise_id):
        raise HTTPException(status_code=403, detail="先加入这门课的班级")
    exercise = store().get_exercise(payload.exercise_id)
    if exercise and not exercise.get("is_public") and not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="这道题暂未公开")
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
            "exam_wrong": list(store().exam_progress(user["id"])["wrong"].values())[:10],
            "stats": {"attempts": total, "passed": passed}}


@router.get("/me/plan")
def my_plan(request: Request, course_id: int | None = None):
    user = _user(request)
    attempts = store().list_attempts(user["id"], limit=20)
    courses = store().list_courses(user["id"])
    if not courses:
        return {"ok": True, "plan": {"focus_kp": "", "next_exercises": [],
                                     "review_plan": "先加入班级，加入后才会有课程和练习计划",
                                     "rationale": ""}}
    current = next((c for c in courses if course_id and int(c["id"]) == int(course_id)), courses[0])
    outline = store().outline(current["id"], user["id"])
    exercises = []
    for chapter in outline.get("chapters", []):
        for item in chapter["exercises"]:
            exercises.append(item)
    plan = agents.make_plan(store().get_mastery(user["id"]), attempts, exercises,
                            use_llm=False)
    pending = store().pending_assignments(user["id"], current["id"])
    plan["pending_assignments"] = pending
    plan["pending_course"] = current["name"]
    if pending:
        plan["review_plan"] = f"{current['name']} 还有 {len(pending)} 个作业/考试未完成，先完成它们，再按计划复习。"
    return {"ok": True, "plan": plan}


def _user_name(user_id: int) -> str:
    try:
        from .. import db

        with db.cursor() as conn:
            row = conn.execute("SELECT name FROM users WHERE id = ?", (user_id,)).fetchone()
            return row["name"] if row else f"用户{user_id}"
    except Exception:                                # noqa: BLE001
        return f"用户{user_id}"


def _class_access(class_id: int, request: Request) -> tuple[dict, dict, str]:
    user = _user(request)
    cls = store().get_class(class_id)
    if not cls:
        raise HTTPException(status_code=404, detail="班级不存在")
    role = "teacher" if (cls.get("teacher_user_id") == user["id"] or user.get("is_admin")) else ""
    if not role:
        with store().conn() as conn:
            row = conn.execute(
                "SELECT role FROM enrollments WHERE class_id = ? AND user_id = ?",
                (class_id, user["id"]),
            ).fetchone()
        role = row["role"] if row else ""
    if not role:
        raise HTTPException(status_code=403, detail="你不在这个班级里")
    cls["teacher_name"] = _user_name(cls.get("teacher_user_id") or 0)
    return user, cls, role


@router.get("/admin/content")
def admin_content(request: Request):
    user = _teacher(request)
    return {"ok": True, "courses": store().admin_content(
        owner_user_id=user["id"], is_admin=bool(user.get("is_admin")))}


@router.post("/admin/courses")
def admin_create_course(payload: CourseCreateRequest, request: Request):
    user = _teacher(request)
    name = (payload.name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="课程名不能为空")
    course = store().create_course(name, payload.description, payload.kb_prefix,
                                   owner_user_id=user["id"])
    # 每门课自动开一个「选课单元」：学生用课程码加入，课程之间学生互相独立
    cls = store().create_class(name, course["id"], user["id"],
                               term="", description=payload.description)
    store().enroll(cls["id"], user["id"], "teacher", user["name"])
    course["class_id"] = cls["id"]
    course["invite_code"] = cls["invite_code"]
    return {"ok": True, "course": course}


@router.post("/admin/courses/{course_id}/open")
def admin_open_course(course_id: int, request: Request):
    user = _teacher(request)
    courses = {c["id"]: c for c in store().admin_content(
        owner_user_id=user["id"], is_admin=bool(user.get("is_admin")))}
    course = courses.get(course_id)
    if not course:
        raise HTTPException(status_code=404, detail="课程不存在或无权管理")
    _manage_course(user, course_id)
    cls = None
    with store().conn() as conn:
        row = conn.execute("SELECT * FROM classes WHERE course_id = ? ORDER BY id LIMIT 1",
                           (course_id,)).fetchone()
        if row:
            cls = dict(row)
    if not cls:
        cls = store().create_class(course["name"], course_id, user["id"],
                                   description=course.get("description") or "")
        store().enroll(cls["id"], user["id"], "teacher", user["name"])
    return {"ok": True, "class": cls}


@router.post("/admin/chapters")
def admin_create_chapter(payload: ChapterCreateRequest, request: Request):
    user = _teacher(request)
    _manage_course(user, payload.course_id)
    if not (payload.title or "").strip():
        raise HTTPException(status_code=400, detail="章节名不能为空")
    return {"ok": True, "chapter": store().create_chapter(
        payload.course_id, payload.title.strip(), payload.order_no, payload.kp_tags)}


@router.post("/admin/generate_question")
def admin_generate_question(payload: GenerateQuestionRequest, request: Request):
    user = _teacher(request)
    if payload.chapter_id:
        chapter_course = store().chapter_context(payload.chapter_id)
        if not chapter_course:
            raise HTTPException(status_code=404, detail="章节不存在")
        _manage_course(user, int(chapter_course["course_id"]))
    topic = (payload.topic or "").strip()
    if not topic:
        raise HTTPException(status_code=400, detail="先填一个出题主题")
    chapter = store().chapter_context(payload.chapter_id) if payload.chapter_id else {}
    kps = []
    if chapter.get("kp_tags"):
        try:
            raw_kps = json.loads(chapter["kp_tags"])
            kps = [str(x) for x in raw_kps if str(x).strip()]
        except (TypeError, ValueError):
            kps = []
    scope = ""
    if chapter:
        scope = (f"课程《{chapter.get('course_name') or ''}》"
                 f" / 章节《{chapter.get('title') or ''}》")
        if kps:
            scope += "；本章知识点：" + "、".join(kps)
    kb_text = ""
    try:
        from ..kb import search as kb_search

        kb_query = " ".join([str(chapter.get("course_name") or ""),
                             str(chapter.get("title") or ""), " ".join(kps), topic]).strip()
        kb_text = kb_search(kb_query[:200], top_k=3)
    except Exception:                                # noqa: BLE001
        kb_text = ""
    qtype = payload.type if payload.type in ("code", "choice", "multi", "fill", "analysis") else "code"
    if qtype != "code":
        last_error = ""
        for attempt in range(2):
            try:
                data = agents.generate_question(
                    topic, qtype=qtype, difficulty=payload.difficulty, mode=payload.mode,
                    kb_text=kb_text, scope=scope)
                return {"ok": True, "question": data,
                        "validation": {"verdict": "pass", "type": qtype},
                        "kb_used": bool(kb_text)}
            except Exception as exc:                 # noqa: BLE001
                last_error = str(exc)
        raise HTTPException(status_code=502, detail=f"AI 出题失败：{last_error}") from None
    last_error = ""
    for attempt in range(2):
        try:
            data = agents.generate_code_question(
                topic, difficulty=payload.difficulty, mode=payload.mode,
                language=payload.language, kb_text=kb_text, scope=scope)
        except Exception as exc:                     # noqa: BLE001
            last_error = str(exc)
            continue
        tests = list(data.get("sample_tests") or []) + list(data.get("hidden_tests") or [])
        result = judge.judge_code(0, data.get("reference_solution") or "", tests)
        if result.verdict == "pass":
            return {"ok": True, "question": data,
                    "validation": {"verdict": "pass", "passed": result.passed,
                                   "total": result.total, "backend": result.backend},
                    "kb_used": bool(kb_text)}
        last_error = f"参考解没通过沙箱：{result.passed}/{result.total}，{result.stderr[:200]}"
    raise HTTPException(status_code=502, detail=f"AI 出题失败：{last_error}")


@router.post("/admin/exercises")
def admin_create_exercise(payload: ExerciseCreateRequest, request: Request):
    user = _teacher(request)
    chapter_course = store().chapter_context(payload.chapter_id)
    if not chapter_course:
        raise HTTPException(status_code=404, detail="章节不存在")
    _manage_course(user, int(chapter_course["course_id"]))
    if payload.type not in ("choice", "multi", "fill", "code", "analysis"):
        raise HTTPException(status_code=400, detail="题型只能是 choice/multi/fill/code/analysis")
    if not (payload.title or "").strip() or not (payload.stem or "").strip():
        raise HTTPException(status_code=400, detail="题目标题和题面不能为空")
    if payload.type == "code":
        samples = [t for t in (payload.sample_tests or []) if isinstance(t, dict)]
        hidden = [t for t in (payload.hidden_tests or []) if isinstance(t, dict)]
        if not hidden:
            raise HTTPException(status_code=400, detail="编程题至少给一组隐藏测试点（学生不可见，用于判分）")
        sample_inputs = {str(t.get("input") or "").strip() for t in samples}
        if any(str(t.get("input") or "").strip() in sample_inputs for t in hidden):
            raise HTTPException(status_code=400, detail="隐藏测试点不能和示例测试点重复")
    attachment = {}
    if payload.attachment_data:
        try:
            attachment = attachments.save_attachment(payload.attachment_data, payload.attachment_name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "exercise": store().create_exercise(
        payload.chapter_id, payload.type, payload.title.strip(), payload.stem,
        options=payload.options, answer=payload.answer,
        starter_code=payload.starter_code, explanation=payload.explanation,
        difficulty=payload.difficulty, kp_tags=payload.kp_tags,
        source_ref=payload.source_ref, sample_tests=payload.sample_tests,
        hidden_tests=payload.hidden_tests,
        attachment_url=attachment.get("url", ""),
        attachment_name=attachment.get("name", ""),
        attachment_type=attachment.get("type", ""),
        language=payload.language or "python", is_public=payload.is_public)}


@router.delete("/admin/exercises/{exercise_id}")
def admin_delete_exercise(exercise_id: int, request: Request):
    _teacher(request)
    if not store().delete_exercise(exercise_id):
        raise HTTPException(status_code=404, detail="题目不存在")
    return {"ok": True}


@router.get("/classes/mine")
def my_classes(request: Request):
    user = _user(request)
    classes = store().list_my_classes(user["id"])
    for item in classes:
        item["teacher_name"] = _user_name(item.get("teacher_user_id") or 0)
        item["assignments"] = store().list_assignments(
            item["id"], user_id=user["id"], for_teacher=item.get("my_role") == "teacher")
    return {"ok": True, "classes": classes}


@router.post("/classes")
def create_class(payload: ClassCreateRequest, request: Request):
    user = _teacher(request)
    name = (payload.name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="班级名称不能为空")
    cls = store().create_class(name, payload.course_id, user["id"],
                               term=payload.term, description=payload.description)
    store().enroll(cls["id"], user["id"], "teacher", user["name"])
    cls["teacher_name"] = user["name"]
    cls["my_role"] = "teacher"
    return {"ok": True, "class": cls}


@router.post("/classes/join")
def join_class(payload: ClassJoinRequest, request: Request):
    user = _user(request)
    result = store().join_class(payload.code, user["id"], user["name"])
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error") or "加入失败")
    cls = result["class"]
    cls["teacher_name"] = _user_name(cls.get("teacher_user_id") or 0)
    return {"ok": True, "class": cls, "already": result.get("already", False)}


@router.get("/classes/{class_id}")
def class_detail(class_id: int, request: Request):
    user, cls, role = _class_access(class_id, request)
    with store().conn() as conn:
        roster = [dict(r) for r in conn.execute(
            "SELECT user_id, role, display_name, joined_at FROM enrollments "
            "WHERE class_id = ? ORDER BY role DESC, user_id", (class_id,))]
    cls["roster"] = roster
    cls["student_count"] = sum(1 for r in roster if r["role"] == "student")
    cls["assignments"] = store().list_assignments(
        class_id, user_id=user["id"], for_teacher=(role == "teacher"))
    return {"ok": True, "class": cls, "my_role": role}


@router.delete("/classes/{class_id}/students/{user_id}")
def remove_student(class_id: int, user_id: int, request: Request):
    _, cls, role = _class_access(class_id, request)
    if role != "teacher":
        raise HTTPException(status_code=403, detail="只有教师可以移除学生")
    if not store().remove_student(class_id, user_id):
        raise HTTPException(status_code=404, detail="这个学生不在班级里")
    return {"ok": True}


@router.post("/classes/{class_id}/assignments")
def create_assignment(class_id: int, payload: AssignmentCreateRequest, request: Request):
    user, cls, role = _class_access(class_id, request)
    if role != "teacher":
        raise HTTPException(status_code=403, detail="只有教师可以发布作业")
    title = (payload.title or "").strip() or "未命名作业"
    if not payload.exercise_ids and not (payload.description or "").strip() and not payload.questions:
        raise HTTPException(status_code=400, detail="至少选一道题、写作业说明，或出一道自定义题")
    kind = payload.kind if payload.kind in ("homework", "exam") else "homework"
    item = store().create_assignment(class_id, title, payload.exercise_ids,
                                     due_at=payload.due_at, created_by=user["id"],
                                     description=(payload.description or "").strip(),
                                     questions=payload.questions, kind=kind,
                                     duration_minutes=payload.duration_minutes,
                                     start_at=payload.start_at,
                                     ai_grade=payload.ai_grade,
                                     ai_strictness=payload.ai_strictness,
                                     no_paste=payload.no_paste,
                                     warn_switch=payload.warn_switch,
                                     switch_limit=payload.switch_limit)
    return {"ok": True, "assignment": item}


def _exam_paper(assignment: dict) -> list:
    paper = []
    for exercise_id in assignment.get("exercise_ids") or []:
        exercise = store().get_exercise(int(exercise_id))
        if not exercise:
            continue
        paper.append({
            "kind": "exercise", "id": exercise["id"], "type": exercise["type"],
            "title": exercise["title"], "stem": exercise["stem"],
            "options": exercise.get("options") or [],
            "starter_code": exercise.get("starter_code") or "",
            "difficulty": exercise.get("difficulty"),
            "attachment_url": exercise.get("attachment_url") or "",
            "attachment_name": exercise.get("attachment_name") or "",
            "attachment_type": exercise.get("attachment_type") or "",
            "language": exercise.get("language") or "python",
        })
    for index, question in enumerate(assignment.get("questions") or []):
        paper.append({
            "kind": "custom", "id": f"q{index}", "type": question.get("type") or "fill",
            "title": "", "stem": question.get("stem") or "",
            "options": question.get("options") or [], "starter_code": "",
        })
    order = {"choice": 0, "multi": 1, "fill": 2, "analysis": 3, "code": 4}
    paper.sort(key=lambda q: order.get(q.get("type"), 9))
    return paper


def _grade_exam(assignment: dict, answers: list,
                elapsed_seconds: float | None = None) -> tuple[list, float, str]:
    paper = _exam_paper(assignment)
    results, pending, total_score = [], False, 0.0
    for index, question in enumerate(paper):
        got = (answers[index] if index < len(answers) else "")
        item = {"index": index, "question_type": question["type"],
                "score": 0.0, "ok": False, "feedback": "", "pending": False}
        if question["kind"] == "custom":
            custom = (assignment.get("questions") or [])[int(str(question["id"])[1:])]
            expected = str(custom.get("answer") or "").strip()
            if question["type"] in ("analysis", "short"):
                if assignment.get("ai_grade"):
                    graded = agents.grade_short_answer(
                        question.get("stem") or "", expected, got,
                        strictness=assignment.get("ai_strictness") or 3)
                    item.update({"score": graded["score"], "ok": graded["score"] >= 0.6,
                                 "feedback": graded["feedback"], "ai": True})
                else:
                    item["pending"] = True
                    pending = True
            elif question["type"] == "choice":
                item["ok"] = got.strip().upper()[:1] == expected.upper()[:1] and bool(got.strip())
                item["score"] = 1.0 if item["ok"] else 0.0
            elif question["type"] == "multi":
                item["ok"] = bool(got.strip()) and _letters(got) == _letters(expected)
                item["score"] = 1.0 if item["ok"] else 0.0
            else:
                item["ok"] = got.strip().lower() == expected.lower() and bool(got.strip())
                item["score"] = 1.0 if item["ok"] else 0.0
        else:
            exercise = store().get_exercise(int(question["id"]), include_answer=True)
            if question["type"] == "code":
                tests = store().get_tests(int(question["id"]), sample=False) or store().get_tests(
                    int(question["id"]), sample=True)
                judged = judge.judge_code(int(question["id"]), got or "", tests) if tests else None
                item["ok"] = bool(judged and judged.verdict == "pass")
                item["score"] = 1.0 if item["ok"] else 0.0
                detected = ai_detect.score_code(got or "", elapsed_seconds=elapsed_seconds)
                item["ai_suspicion"] = detected["score"]
                item["ai_level"] = detected["level"]
                item["ai_method"] = "rules"
                item["ai_rule_score"] = detected["score"]
                item["ai_reasons"] = detected["reasons"][:4]
                item["ai_pending"] = True
                item["ai_queued_at"] = time.time()
            elif question["type"] == "analysis":
                if assignment.get("ai_grade"):
                    graded = agents.grade_short_answer(
                        exercise.get("stem") or "",
                        exercise.get("answer") or exercise.get("explanation") or "",
                        got, strictness=assignment.get("ai_strictness") or 3)
                    item.update({"score": graded["score"], "ok": graded["score"] >= 0.6,
                                 "feedback": graded["feedback"], "ai": True})
                else:
                    item["pending"] = True
                    pending = True
            elif question["type"] == "choice":
                item["ok"] = got.strip().upper()[:1] == str(exercise.get("answer") or "").upper()[:1] and bool(got.strip())
                item["score"] = 1.0 if item["ok"] else 0.0
            elif question["type"] == "multi":
                item["ok"] = bool(got.strip()) and _letters(got) == _letters(str(exercise.get("answer") or ""))
                item["score"] = 1.0 if item["ok"] else 0.0
            else:
                item["ok"] = got.strip().lower() == str(exercise.get("answer") or "").strip().lower() and bool(got.strip())
                item["score"] = 1.0 if item["ok"] else 0.0
        total_score += float(item["score"])
        results.append(item)
    score = round(total_score / len(paper), 3) if paper else 0.0
    return results, score, "pending" if pending else "submitted"


def _exam_expired(assignment: dict, submission: dict, now: float) -> bool:
    if not submission or submission.get("status") != "doing":
        return False
    due = assignment.get("due_at")
    if due and now > float(due):
        return True
    duration = int(assignment.get("duration_minutes") or 0)
    started = submission.get("started_at")
    return bool(duration and started and now > float(started) + duration * 60)


def _enqueue_exam_suspicion(assignment: dict, user_id: int, answers: list,
                            elapsed_seconds: float | None) -> None:
    for index, exercise_id in enumerate(assignment.get("exercise_ids") or []):
        exercise = store().get_exercise(int(exercise_id))
        if exercise and exercise.get("type") == "code":
            code = answers[index] if index < len(answers) else ""
            ai_jobs.enqueue_exam(int(assignment["id"]), user_id, index, code or "",
                                 exercise, elapsed_seconds=elapsed_seconds)


def _finalize_expired(assignment: dict, submission: dict) -> dict:
    now = time.time()
    if not _exam_expired(assignment, submission, now):
        return submission
    answers = submission.get("answers") or []
    elapsed = None
    if submission.get("started_at"):
        elapsed = max(0.0, time.time() - float(submission["started_at"]))
    results, score, status = _grade_exam(assignment, answers, elapsed_seconds=elapsed)
    duration = int(assignment.get("duration_minutes") or 0)
    reason = "timeout" if (duration and submission.get("started_at")
                           and time.time() > float(submission["started_at"]) + duration * 60) else "deadline"
    store().submit_exam(int(assignment["id"]), int(submission["user_id"]), answers, score,
                        details=results, status=status, forced=True, forced_reason=reason)
    _enqueue_exam_suspicion(assignment, int(submission["user_id"]), answers, elapsed)
    return store().get_exam_submission(int(assignment["id"]), int(submission["user_id"]))


@router.get("/exams/{assignment_id}")
def exam_paper(assignment_id: int, request: Request):
    user = _user(request)
    assignment = store().get_assignment(assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="作业/考试不存在")
    _, _, role = _class_access(assignment["class_id"], request)
    submission = store().get_exam_submission(assignment_id, user["id"])
    if submission:
        submission = _finalize_expired(assignment, submission)
    now = time.time()
    if assignment.get("due_at") and now > float(assignment["due_at"]):
        if not submission and role != "teacher":
            raise HTTPException(status_code=400, detail="已过截止时间")
    return {
        "ok": True,
        "assignment": {
            "id": assignment.get("id"),
            "title": assignment.get("title"),
            "description": assignment.get("description") or "",
            "kind": assignment.get("kind"),
            "due_at": assignment.get("due_at"),
            "duration_minutes": assignment.get("duration_minutes") or 0,
            "start_at": assignment.get("start_at"),
            "class_id": assignment.get("class_id"),
            "ai_grade": bool(assignment.get("ai_grade")),
            "ai_strictness": int(assignment.get("ai_strictness") or 3),
            "no_paste": bool(assignment.get("no_paste")),
            "warn_switch": bool(assignment.get("warn_switch")),
            "switch_limit": int(assignment.get("switch_limit") or 0),
        },
        "questions": _exam_paper(assignment),
        "submission": submission or None,
        "server_time": now,
        "my_role": role,
    }


@router.post("/exams/{assignment_id}/start")
def exam_start(assignment_id: int, request: Request):
    user = _user(request)
    assignment = store().get_assignment(assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="作业/考试不存在")
    _class_access(assignment["class_id"], request)
    now = time.time()
    if assignment.get("due_at") and now > float(assignment["due_at"]):
        raise HTTPException(status_code=400, detail="已过截止时间")
    submission = store().start_exam(assignment_id, user["id"])
    submission = _finalize_expired(assignment, submission)
    return {"ok": True, "started_at": submission.get("started_at"),
            "forced": submission.get("status") != "doing",
            "duration_minutes": assignment.get("duration_minutes") or 0,
            "submission": submission}


@router.post("/exams/{assignment_id}/submit")
def exam_submit(assignment_id: int, payload: ExamSubmitRequest, request: Request):
    user = _user(request)
    assignment = store().get_assignment(assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="作业/考试不存在")
    _class_access(assignment["class_id"], request)
    submission = store().get_exam_submission(assignment_id, user["id"]) or store().start_exam(
        assignment_id, user["id"])
    now = time.time()
    if _exam_expired(assignment, submission, now):
        submission = _finalize_expired(assignment, submission)
        return {"ok": True, "score": submission.get("score") or 0.0,
                "correct": sum(1 for r in (submission.get("details") or []) if r.get("ok")),
                "total": len(submission.get("details") or []),
                "results": submission.get("details") or [],
                "status": submission.get("status"), "forced": True}
    if assignment.get("due_at") and now > float(assignment["due_at"]):
        raise HTTPException(status_code=400, detail="已过截止时间")
    answers = list(payload.answers or [])
    elapsed = max(0.0, now - float(submission["started_at"])) if submission.get("started_at") else None
    results, score, status = _grade_exam(assignment, answers, elapsed_seconds=elapsed)
    forced_reason = payload.forced_reason if payload.forced_reason in ("timeout", "switch_limit", "deadline") else ""
    store().submit_exam(assignment_id, user["id"], answers, score,
                        details=results, status=status,
                        forced=bool(forced_reason), forced_reason=forced_reason)
    _enqueue_exam_suspicion(assignment, user["id"], answers, elapsed)
    store().record_event(user["id"], "exam_submit", {"assignment_id": assignment_id, "score": score})
    return {"ok": True, "score": score,
            "correct": sum(1 for r in results if r["ok"]),
            "total": len(results), "results": results, "status": status}


@router.post("/exams/{assignment_id}/draft")
def exam_draft(assignment_id: int, payload: ExamSubmitRequest, request: Request):
    user = _user(request)
    assignment = store().get_assignment(assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="作业/考试不存在")
    _class_access(assignment["class_id"], request)
    submission = store().get_exam_submission(assignment_id, user["id"])
    if not submission:
        submission = store().start_exam(assignment_id, user["id"])
    if submission.get("status") != "doing":
        return {"ok": True, "saved": False, "status": submission.get("status")}
    now = time.time()
    if _exam_expired(assignment, submission, now):
        _finalize_expired(assignment, submission)
        return {"ok": True, "saved": False, "forced": True}
    store().save_exam_draft(assignment_id, user["id"], list(payload.answers or []))
    return {"ok": True, "saved": True}


@router.get("/exams/{assignment_id}/submissions")
def exam_submissions(assignment_id: int, request: Request):
    _user(request)
    assignment = store().get_assignment(assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="作业/考试不存在")
    _, _, role = _class_access(assignment["class_id"], request)
    if role != "teacher":
        raise HTTPException(status_code=403, detail="只有教师可以看成绩")
    rows = store().list_exam_submissions(assignment_id)
    for row in rows:
        if row.get("status") == "doing":
            _finalize_expired(assignment, row)
    rows = store().list_exam_submissions(assignment_id)
    # 进程重启会丢线程队列；教师打开答卷时把遗留的 pending 任务重新入队
    now_ts = time.time()
    exercise_ids = assignment.get("exercise_ids") or []
    for row in rows:
        answers = row.get("answers") or []
        for index, detail in enumerate(row.get("details") or []):
            if not detail.get("ai_pending"):
                continue
            if index >= len(exercise_ids):
                continue
            exercise = store().get_exercise(int(exercise_ids[index]))
            if not exercise or exercise.get("type") != "code":
                continue
            queued = float(detail.get("ai_queued_at") or 0)
            submitted = float(row.get("submitted_at") or 0)
            if (queued and now_ts - queued > 90) or (not queued and submitted and now_ts - submitted > 90):
                # 进程重启/模型卡死导致任务丢失：不要再让教师无限等
                store.update_exam_ai(assignment_id, row["user_id"], index, {
                    "score": float(detail.get("ai_suspicion") or 0),
                    "level": detail.get("ai_level") or "low",
                    "method": "rules", "ai_used": False,
                    "reasons": ["AI 分析超时，已退回规则分，可重新提交触发"],
                    "ai_pending": False,
                })
                continue
            if queued and now_ts - queued < 60:
                continue
            elapsed = None
            if row.get("started_at") and row.get("submitted_at"):
                elapsed = max(0.0, float(row["submitted_at"]) - float(row["started_at"]))
            ai_jobs.enqueue_exam(assignment_id, row["user_id"], index,
                                 answers[index] if index < len(answers) else "",
                                 exercise, elapsed_seconds=elapsed)
            store.touch_exam_ai(assignment_id, row["user_id"], index, now_ts)
    return {"ok": True, "submissions": [
        {"user_id": r["user_id"], "name": _user_name(r["user_id"]),
         "score": r["score"], "status": r["status"],
         "started_at": r.get("started_at"), "submitted_at": r["submitted_at"],
         "forced": bool(r.get("forced")), "forced_reason": r.get("forced_reason") or "",
         "duration_seconds": int(max(0, (r.get("submitted_at") or 0) - (r.get("started_at") or 0)))
         if r.get("submitted_at") and r.get("started_at") else 0,
         "answers": r.get("answers") or [], "details": r.get("details") or []}
        for r in rows]}


@router.delete("/exams/{assignment_id}/submissions/{student_id}")
def exam_reset_submission(assignment_id: int, student_id: int, request: Request):
    _user(request)
    assignment = store().get_assignment(assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="作业/考试不存在")
    _, _, role = _class_access(assignment["class_id"], request)
    if role != "teacher":
        raise HTTPException(status_code=403, detail="只有教师可以重置")
    store().delete_exam_submission(assignment_id, student_id)
    return {"ok": True}


@router.post("/exams/{assignment_id}/grade/{student_id}")
def exam_manual_grade(assignment_id: int, student_id: int,
                      payload: ManualGradeRequest, request: Request):
    _user(request)
    assignment = store().get_assignment(assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="作业/考试不存在")
    _, _, role = _class_access(assignment["class_id"], request)
    if role != "teacher":
        raise HTTPException(status_code=403, detail="只有教师可以批改")
    submission = store().get_exam_submission(assignment_id, student_id)
    if not submission:
        raise HTTPException(status_code=404, detail="学生还没有提交")
    details = submission.get("details") or []
    by_index = {item["index"]: item for item in details}
    for grade in payload.grades:
        item = by_index.get(grade.index)
        if not item:
            continue
        item["score"] = max(0.0, min(1.0, float(grade.score)))
        item["feedback"] = grade.feedback
        item["pending"] = False
        item["ok"] = item["score"] >= 0.6
        item["manual"] = True
    score = round(sum(float(i.get("score") or 0) for i in details) / len(details), 3) if details else 0.0
    status = "pending" if any(i.get("pending") for i in details) else "graded"
    store().update_exam_grading(assignment_id, student_id, details, score, status)
    return {"ok": True, "score": score, "status": status}


@router.get("/assignments/{assignment_id}")
def assignment_detail(assignment_id: int, request: Request):
    user = _user(request)
    assignment = store().get_assignment(assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="作业不存在")
    _, _, role = _class_access(assignment["class_id"], request)
    answer = store().get_assignment_answer(assignment_id, user["id"])
    return {"ok": True, "assignment": assignment, "my_answer": answer, "my_role": role}


@router.post("/assignments/{assignment_id}/submit")
def assignment_submit(assignment_id: int, payload: AssignmentSubmitRequest, request: Request):
    user = _user(request)
    assignment = store().get_assignment(assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="作业不存在")
    _class_access(assignment["class_id"], request)
    questions = assignment.get("questions") or []
    if not questions:
        raise HTTPException(status_code=400, detail="这份作业没有自定义题目")
    answers = list(payload.answers or [])
    results, correct = [], 0
    for index, question in enumerate(questions):
        got = (answers[index] if index < len(answers) else "").strip()
        expected = str(question.get("answer") or "").strip()
        if question.get("type") == "choice":
            ok = got.upper()[:1] == expected.upper()[:1] and bool(got)
        else:
            ok = got.lower() == expected.lower() and bool(got)
        correct += 1 if ok else 0
        results.append({"index": index, "ok": ok})
    score = round(correct / len(questions), 3)
    store().submit_assignment_answers(assignment_id, user["id"], answers, score)
    store().record_event(user["id"], "assignment_submit", {
        "assignment_id": assignment_id, "score": score})
    return {"ok": True, "score": score, "correct": correct, "total": len(questions), "results": results}


@router.patch("/classes/{class_id}/assignments/{assignment_id}")
def update_assignment(class_id: int, assignment_id: int,
                      payload: AssignmentUpdateRequest, request: Request):
    _, _, role = _class_access(class_id, request)
    if role != "teacher":
        raise HTTPException(status_code=403, detail="只有教师可以修改设置")
    kind = payload.kind if payload.kind in ("homework", "exam") else "homework"
    ok = store().update_assignment_settings(class_id, assignment_id, {
        "title": (payload.title or "").strip() or "未命名作业",
        "kind": kind,
        "due_at": payload.due_at,
        "duration_minutes": max(0, int(payload.duration_minutes or 0)),
        "description": (payload.description or "").strip(),
        "ai_grade": 1 if payload.ai_grade else 0,
        "ai_strictness": max(1, min(5, int(payload.ai_strictness or 3))),
        "no_paste": 1 if payload.no_paste else 0,
        "warn_switch": 1 if payload.warn_switch else 0,
        "switch_limit": max(0, int(payload.switch_limit or 0)),
    })
    if not ok:
        raise HTTPException(status_code=404, detail="作业不存在")
    return {"ok": True, "assignment": store().get_assignment(assignment_id)}


@router.delete("/classes/{class_id}/assignments/{assignment_id}")
def delete_assignment(class_id: int, assignment_id: int, request: Request):
    _, _, role = _class_access(class_id, request)
    if role != "teacher":
        raise HTTPException(status_code=403, detail="只有教师可以撤回作业")
    if not store().delete_assignment(class_id, assignment_id):
        raise HTTPException(status_code=404, detail="作业不存在")
    return {"ok": True}


@router.post("/attempts/{attempt_id}/analysis")
def analyze_attempt(attempt_id: int, request: Request):
    user = _user(request)
    row = store().get_attempt(attempt_id)
    if not row:
        raise HTTPException(status_code=404, detail="提交不存在")
    if row["user_id"] != user["id"] and not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="只能分析自己的提交")
    exercise = store().get_exercise(row["exercise_id"], include_answer=True)
    data = agents.deep_analyze(exercise, row)
    store().record_event(user["id"], "deep_analyze", {"attempt_id": attempt_id})
    return {"ok": True, "analysis": data["analysis"]}



@router.get("/classes/{class_id}/assignments")
def list_assignments(class_id: int, request: Request):
    user, cls, role = _class_access(class_id, request)
    items = store().list_assignments(class_id, user_id=user["id"],
                                     for_teacher=(role == "teacher"))
    return {"ok": True, "assignments": items}


@router.get("/teacher/classes")
def teacher_classes(request: Request):
    user = _teacher(request)
    classes = [c for c in store().list_my_classes(user["id"]) if c.get("my_role") == "teacher"]
    return {"ok": True, "classes": classes}


@router.get("/classes/{class_id}/leaderboard")
def class_leaderboard(class_id: int, request: Request):
    _user(request)
    items = store().class_leaderboard(class_id)
    return {"ok": True, "leaderboard": items}


def _teacher_class(class_id: int, request: Request):
    user, cls, role = _class_access(class_id, request)
    if role != "teacher":
        raise HTTPException(status_code=403, detail="只能查看自己的课程")
    return user, cls


@router.get("/teacher/classes/{class_id}/overview")
def teacher_overview(class_id: int, request: Request):
    _teacher_class(class_id, request)
    data = store().class_overview(class_id)
    if not data:
        raise HTTPException(status_code=404, detail="班级不存在")
    return {"ok": True, "overview": data}


@router.get("/teacher/classes/{class_id}/heatmap")
def teacher_heatmap(class_id: int, request: Request):
    _teacher_class(class_id, request)
    data = store().class_heatmap(class_id)
    if not data:
        raise HTTPException(status_code=404, detail="班级不存在")
    return {"ok": True, "heatmap": data}


@router.get("/teacher/exercises/{exercise_id}")
def teacher_exercise_detail(exercise_id: int, request: Request):
    user = _teacher(request)
    chapter = store().chapter_of_exercise(exercise_id)
    if not chapter:
        raise HTTPException(status_code=404, detail="题目不存在")
    _manage_course(user, int(chapter["course_id"]))
    exercise = store().get_exercise(exercise_id, include_answer=True)
    if not exercise:
        raise HTTPException(status_code=404, detail="题目不存在")
    return {"ok": True, "exercise": exercise, "tests": store().get_tests(exercise_id)}


@router.get("/teacher/classes/{class_id}/ai-suspicion")
def teacher_ai_suspicion(class_id: int, request: Request):
    _teacher_class(class_id, request)
    rows = store().high_suspicion_attempts(class_id, threshold=55)
    return {"ok": True, "items": [
        {"attempt_id": r["id"], "user_id": r["user_id"], "name": _user_name(r["user_id"]),
         "exercise_id": r["exercise_id"], "title": r.get("title") or f"#{r['exercise_id']}",
         "score": round(float(r.get("ai_suspicion") or 0), 1),
         "verdict": r.get("verdict"), "created_at": r.get("created_at"),
         "detail": json.loads(r.get("ai_suspicion_detail") or "{}")}
        for r in rows]}
@router.get("/teacher/classes/{class_id}/students")
def teacher_students(class_id: int, request: Request):
    _teacher_class(class_id, request)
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
            "obs": cloud.obs_health(),
            "functiongraph": {**cloud.functiongraph_health(),
                              "backend": config.EDU_JUDGE_BACKEND,
                              "configured": bool(config.EDU_JUDGE_FUNCTION_URN)},
            "lts": cloud.lts_health(),
        },
    }
