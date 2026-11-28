"""教育域 API 测试：鉴权、题面、提交、教师权限。"""
import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from deck.edu import content
from deck.edu.api import router, set_store
from deck.edu.store import EduStore


@pytest.fixture()
def client(tmp_path):
    store = EduStore(str(tmp_path / "edu.db")).init()
    store.upsert_content(content.COURSE, content.CHAPTER, content.EXERCISES)
    store.ensure_class(1, "计科 2024-1", 1, teacher_user_id=9)
    store.enroll(1, 1, "student", "张三")
    set_store(store)

    app = FastAPI()
    app.include_router(router)

    @app.middleware("http")
    async def fake_user(request: Request, call_next):
        role = request.headers.get("x-test-role", "student")
        request.state.user = {
            "id": 9 if role == "teacher" else 1,
            "name": "teacher" if role == "teacher" else "student",
            "is_admin": role == "teacher",
        }
        return await call_next(request)

    yield TestClient(app)
    set_store(None)


def test_courses_and_exercise(client):
    data = client.get("/api/edu/courses").json()
    assert data["ok"] and data["courses"][0]["total_exercises"] == 20

    exercise = client.get("/api/edu/exercises/13").json()["exercise"]
    assert exercise["type"] == "code"
    assert "hidden_tests" not in exercise
    assert exercise["next_id"] == 14


def test_choice_attempt(client):
    exercise = next(e for e in content.EXERCISES if e["type"] == "choice")
    data = client.post("/api/edu/attempts", json={
        "exercise_id": exercise["id"], "answer": exercise["answer"],
    }).json()
    assert data["verdict"] == "pass"
    assert data["mastery_delta"]
    wrong = client.post("/api/edu/attempts", json={
        "exercise_id": exercise["id"], "answer": "Z",
    }).json()
    assert wrong["verdict"] == "fail"


def test_run_code_sample(client, monkeypatch):
    monkeypatch.setattr("deck.edu.api.agents.diagnose", lambda *a, **k: {
        "verdict": "fail", "error_class": "边界条件", "evidence": "",
        "fix_hint": "", "kp_tags": [], "confidence": 0,
    })
    code = "import sys\nprint(' '.join(sys.stdin.read().split()))\n"
    data = client.post("/api/edu/run", json={"exercise_id": 13, "code": code}).json()
    assert data["ok"] and data["result"]["total"] >= 1


def test_teacher_permissions(client):
    assert client.get("/api/edu/teacher/classes").status_code == 403
    data = client.get("/api/edu/teacher/classes", headers={"x-test-role": "teacher"}).json()
    assert data["ok"]
    overview = client.get("/api/edu/teacher/classes/1/overview",
                          headers={"x-test-role": "teacher"}).json()["overview"]
    assert overview["class_id"] == 1


def test_class_management(client):
    created = client.post("/api/edu/classes", headers={"x-test-role": "teacher"},
                          json={"name": "计科 2024-2", "term": "2026-2027"}).json()
    assert created["ok"]
    code = created["class"]["invite_code"]
    class_id = created["class"]["id"]

    joined = client.post("/api/edu/classes/join", json={"code": code}).json()
    assert joined["ok"]

    mine = client.get("/api/edu/classes/mine").json()["classes"]
    assert any(c["id"] == class_id and c["my_role"] == "student" for c in mine)

    detail = client.get(f"/api/edu/classes/{class_id}").json()
    assert detail["my_role"] == "student"
    assert detail["class"]["student_count"] == 1

    assignment = client.post(f"/api/edu/classes/{class_id}/assignments",
                             headers={"x-test-role": "teacher"},
                             json={"title": "第一次作业", "exercise_ids": [1, 2]}).json()
    assert assignment["ok"]
    listing = client.get(f"/api/edu/classes/{class_id}/assignments").json()["assignments"]
    assert listing[0]["total"] == 2


def test_student_cannot_create_class(client):
    assert client.post("/api/edu/classes", json={"name": "X"}).status_code == 403


def test_health(client):
    data = client.get("/api/edu/health").json()
    assert data["ok"]
    assert data["services"]["db"]["backend"] == "sqlite"


def test_assignment_description_and_withdraw(client):
    created = client.post("/api/edu/classes", headers={"x-test-role": "teacher"},
                          json={"name": "自由内容班"}).json()["class"]
    cid = created["id"]
    item = client.post(f"/api/edu/classes/{cid}/assignments",
                       headers={"x-test-role": "teacher"},
                       json={"title": "阅读材料", "exercise_ids": [],
                             "description": "读第 3 章，写一段总结"}).json()["assignment"]
    assert item["id"]
    listing = client.get(f"/api/edu/classes/{cid}/assignments",
                         headers={"x-test-role": "teacher"}).json()["assignments"]
    assert listing[0]["description"].startswith("读第 3 章")
    deleted = client.delete(f"/api/edu/classes/{cid}/assignments/{item['id']}",
                            headers={"x-test-role": "teacher"})
    assert deleted.status_code == 200
    assert client.get(f"/api/edu/classes/{cid}/assignments",
                      headers={"x-test-role": "teacher"}).json()["assignments"] == []


def test_ai_deep_analysis(client, monkeypatch):
    monkeypatch.setattr("deck.edu.api.agents.deep_analyze",
                        lambda exercise, attempt: {"analysis": "## 错在哪里\n边界条件没处理"})
    submitted = client.post("/api/edu/attempts", json={
        "exercise_id": 13, "code": "print('bad')",
    }).json()
    resp = client.post(f"/api/edu/attempts/{submitted['attempt_id']}/analysis", json={})
    assert resp.status_code == 200
    assert "边界条件" in resp.json()["analysis"]


def test_admin_content_creation(client):
    course = client.post("/api/edu/admin/courses", headers={"x-test-role": "teacher"},
                         json={"name": "操作系统"}).json()["course"]
    chapter = client.post("/api/edu/admin/chapters", headers={"x-test-role": "teacher"},
                          json={"course_id": course["id"], "title": "第 1 章 进程"}).json()["chapter"]
    exercise = client.post("/api/edu/admin/exercises", headers={"x-test-role": "teacher"},
                           json={"chapter_id": chapter["id"], "type": "choice",
                                 "title": "进程状态", "stem": "进程有几种基本状态？",
                                 "options": ["A. 1", "B. 2", "C. 3", "D. 4"],
                                 "answer": "C"}).json()["exercise"]
    assert exercise["id"]
    assert client.get("/api/edu/admin/content", headers={"x-test-role": "teacher"}).json()["courses"]
    assert client.get("/api/edu/admin/content", headers={"x-test-role": "student"}).status_code == 403


def test_custom_assignment_questions(client):
    created = client.post("/api/edu/classes", headers={"x-test-role": "teacher"},
                          json={"name": "自定义题班"}).json()["class"]
    cid = created["id"]
    client.post("/api/edu/classes/join", json={"code": created["invite_code"]})
    resp = client.post(f"/api/edu/classes/{cid}/assignments",
                       headers={"x-test-role": "teacher"},
                       json={"title": "自定义作业", "exercise_ids": [], "questions": [
                           {"type": "choice", "stem": "1+1=?",
                            "options": ["A. 1", "B. 2"], "answer": "B"},
                           {"type": "fill", "stem": "树的边数等于结点数减几？", "answer": "1"},
                       ]})
    assert resp.status_code == 200, resp.text
    item = resp.json()["assignment"]
    detail = client.get(f"/api/edu/assignments/{item['id']}").json()
    assert len(detail["assignment"]["questions"]) == 2
    result = client.post(f"/api/edu/assignments/{item['id']}/submit",
                         json={"answers": ["B", "1"]}).json()
    assert result["score"] == 1.0
    again = client.get(f"/api/edu/assignments/{item['id']}").json()
    assert again["my_answer"]["score"] == 1.0


def test_course_creation_opens_offering(client):
    course = client.post("/api/edu/admin/courses", headers={"x-test-role": "teacher"},
                         json={"name": "计算机网络"}).json()["course"]
    assert course["invite_code"]
    assert course["class_id"]


def test_exam_paper_start_submit(client):
    item = client.post("/api/edu/classes/1/assignments",
                       headers={"x-test-role": "teacher"},
                       json={"title": "第 1 章考试", "exercise_ids": [1],
                             "kind": "exam", "duration_minutes": 30}).json()["assignment"]
    paper = client.get(f"/api/edu/exams/{item['id']}").json()
    assert paper["assignment"]["kind"] == "exam"
    assert paper["questions"][0]["type"] == "choice"
    assert "answer" not in paper["questions"][0]
    started = client.post(f"/api/edu/exams/{item['id']}/start", json={}).json()
    assert started["ok"]
    result = client.post(f"/api/edu/exams/{item['id']}/submit",
                         json={"answers": ["B"]}).json()
    assert result["score"] == 1.0
    again = client.get(f"/api/edu/exams/{item['id']}").json()
    assert again["submission"]["status"] == "submitted"


def test_ai_short_answer_grading(client, monkeypatch):
    monkeypatch.setattr("deck.edu.api.agents.grade_short_answer",
                        lambda *a, **k: {"score": 0.8, "feedback": "关键点基本对", "ai": True})
    item = client.post("/api/edu/classes/1/assignments", headers={"x-test-role": "teacher"},
                       json={"title": "AI 判简答", "exercise_ids": [],
                             "questions": [{"type": "analysis", "stem": "什么是进程？",
                                            "answer": "进程是程序的一次执行"}],
                             "ai_grade": True, "ai_strictness": 4}).json()["assignment"]
    client.post(f"/api/edu/exams/{item['id']}/start", json={})
    result = client.post(f"/api/edu/exams/{item['id']}/submit",
                         json={"answers": ["进程是程序运行的过程"]}).json()
    assert result["score"] == 0.8
    assert result["status"] == "submitted"


def test_manual_grading_pending(client):
    item = client.post("/api/edu/classes/1/assignments", headers={"x-test-role": "teacher"},
                       json={"title": "人工判简答", "exercise_ids": [],
                             "questions": [{"type": "analysis", "stem": "什么是线程？",
                                            "answer": "线程是调度的基本单位"}],
                             "ai_grade": False}).json()["assignment"]
    client.post(f"/api/edu/exams/{item['id']}/start", json={})
    result = client.post(f"/api/edu/exams/{item['id']}/submit",
                         json={"answers": ["线程是进程里的执行单元"]}).json()
    assert result["status"] == "pending"
    subs = client.get(f"/api/edu/exams/{item['id']}/submissions",
                      headers={"x-test-role": "teacher"}).json()["submissions"]
    assert subs[0]["answers"][0].startswith("线程")
    graded = client.post(f"/api/edu/exams/{item['id']}/grade/1",
                         headers={"x-test-role": "teacher"},
                         json={"grades": [{"index": 0, "score": 1.0, "feedback": "对"}]}).json()
    assert graded["score"] == 1.0


def test_teacher_can_view_exercise_detail(client):
    data = client.get("/api/edu/teacher/exercises/13",
                      headers={"x-test-role": "teacher"}).json()
    assert data["exercise"]["title"]
    assert "hidden_tests" not in data["exercise"]
    assert data["tests"]
    assert client.get("/api/edu/teacher/exercises/13").status_code == 403


def test_private_question_hidden_from_student_outline(client):
    ex = client.post("/api/edu/admin/exercises", headers={"x-test-role": "teacher"},
                     json={"chapter_id": 1, "type": "choice", "title": "内部题",
                           "stem": "不公开题", "options": ["A. 1", "B. 2"],
                           "answer": "A", "is_public": False}).json()["exercise"]
    student_outline = client.get("/api/edu/courses/1/outline").json()["course"]
    teacher_outline = client.get("/api/edu/courses/1/outline",
                                 headers={"x-test-role": "teacher"}).json()["course"]
    student_ids = [e["id"] for ch in student_outline["chapters"] for e in ch["exercises"]]
    teacher_ids = [e["id"] for ch in teacher_outline["chapters"] for e in ch["exercises"]]
    assert ex["id"] not in student_ids
    assert ex["id"] in teacher_ids
    assert client.get(f"/api/edu/exercises/{ex['id']}").status_code == 403


def test_assignment_progress_after_exam_submit(client):
    item = client.post("/api/edu/classes/1/assignments", headers={"x-test-role": "teacher"},
                       json={"title": "进度考试", "exercise_ids": [1], "kind": "exam"}).json()["assignment"]
    client.post(f"/api/edu/exams/{item['id']}/start", json={})
    client.post(f"/api/edu/exams/{item['id']}/submit", json={"answers": ["B"]})
    listing = client.get("/api/edu/classes/1/assignments").json()["assignments"]
    target = next(a for a in listing if a["id"] == item["id"])
    assert target["submitted"] is True
    assert target["percent"] == 1.0


def test_teacher_can_view_expired_exam(client):
    item = client.post("/api/edu/classes/1/assignments", headers={"x-test-role": "teacher"},
                       json={"title": "已截止考试", "exercise_ids": [1],
                             "kind": "exam", "due_at": 1}).json()["assignment"]
    assert client.get(f"/api/edu/exams/{item['id']}",
                      headers={"x-test-role": "teacher"}).status_code == 200
    assert client.get(f"/api/edu/exams/{item['id']}").status_code == 400


def test_exam_switch_limit_setting(client):
    item = client.post("/api/edu/classes/1/assignments", headers={"x-test-role": "teacher"},
                       json={"title": "切屏限制", "exercise_ids": [1], "kind": "exam",
                             "warn_switch": True, "switch_limit": 2}).json()["assignment"]
    paper = client.get(f"/api/edu/exams/{item['id']}").json()
    assert paper["assignment"]["warn_switch"] is True
    assert paper["assignment"]["switch_limit"] == 2


def test_custom_input_debug_code(client):
    data = client.post("/api/edu/exercises/13/debug", json={
        "code": "import sys\nprint(sys.stdin.read().strip())\n",
        "input": "hello",
    }).json()
    assert data["ok"] is True
    assert data["stdout"].strip() == "hello"


def test_code_question_hidden_tests_not_duplicate_samples(client):
    base = {"chapter_id": 1, "type": "code", "title": "题", "stem": "题面",
            "sample_tests": [{"input": "1", "expected": "1"}]}
    bad = client.post("/api/edu/admin/exercises", headers={"x-test-role": "teacher"},
                      json={**base, "hidden_tests": [{"input": "1", "expected": "1"}]})
    assert bad.status_code == 400
    good = client.post("/api/edu/admin/exercises", headers={"x-test-role": "teacher"},
                       json={**base, "hidden_tests": [
                           {"input": "2", "expected": "2"},
                           {"input": "3", "expected": "3"}]})
    assert good.status_code == 200


def test_fresh_exam_has_no_submission(client):
    item = client.post("/api/edu/classes/1/assignments", headers={"x-test-role": "teacher"},
                       json={"title": "未开始考试", "exercise_ids": [1], "kind": "exam"}).json()["assignment"]
    paper = client.get(f"/api/edu/exams/{item['id']}").json()
    assert paper["submission"] is None


def test_teacher_can_update_assignment_settings(client):
    item = client.post("/api/edu/classes/1/assignments", headers={"x-test-role": "teacher"},
                       json={"title": "设置测试", "exercise_ids": [1]}).json()["assignment"]
    resp = client.patch(f"/api/edu/classes/1/assignments/{item['id']}",
                        headers={"x-test-role": "teacher"},
                        json={"title": "改后标题", "kind": "exam", "ai_grade": True,
                              "ai_strictness": 5, "warn_switch": True, "switch_limit": 3})
    assert resp.status_code == 200
    data = resp.json()["assignment"]
    assert data["title"] == "改后标题"
    assert data["ai_grade"] == 1
    assert data["switch_limit"] == 3
    denied = client.patch(f"/api/edu/classes/1/assignments/{item['id']}",
                          json={"title": "学生改"})
    assert denied.status_code == 403


def test_forced_submission_is_visible_to_teacher(client):
    item = client.post("/api/edu/classes/1/assignments", headers={"x-test-role": "teacher"},
                       json={"title": "强制交卷", "exercise_ids": [1], "kind": "exam"}).json()["assignment"]
    client.post(f"/api/edu/exams/{item['id']}/start", json={})
    client.post(f"/api/edu/exams/{item['id']}/submit",
                json={"answers": ["B"], "forced_reason": "switch_limit"})
    subs = client.get(f"/api/edu/exams/{item['id']}/submissions",
                      headers={"x-test-role": "teacher"}).json()["submissions"]
    assert subs[0]["forced"] is True
    assert subs[0]["forced_reason"] == "switch_limit"


def test_paper_question_order_by_type(client):
    item = client.post("/api/edu/classes/1/assignments", headers={"x-test-role": "teacher"},
                       json={"title": "排序考试", "kind": "exam",
                             "exercise_ids": [13, 1],
                             "questions": [{"type": "fill", "stem": "填空", "answer": "x"}]}).json()["assignment"]
    paper = client.get(f"/api/edu/exams/{item['id']}").json()
    types = [q["type"] for q in paper["questions"]]
    assert types == ["choice", "fill", "code"]
