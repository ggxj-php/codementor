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
            "id": 1, "name": "tester", "is_admin": role == "teacher",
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


def test_health(client):
    data = client.get("/api/edu/health").json()
    assert data["ok"]
    assert data["services"]["db"]["backend"] == "sqlite"
