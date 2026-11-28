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
