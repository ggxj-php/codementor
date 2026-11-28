#!/usr/bin/env python3
"""全功能冒烟测试：页面、鉴权、课程、判题、提示、学情、班级、看板、AI 助教。

用法（默认打本机；比赛环境用 SMOKE_BASE 指向公网）：
    SMOKE_BASE=http://127.0.0.1:8000 \
    SMOKE_STUDENT=demo SMOKE_STUDENT_PASSWORD=demo1234 \
    SMOKE_TEACHER=teacher01 SMOKE_TEACHER_PASSWORD=*** \
    python scripts/smoke_all.py
"""
import json
import os
import sys

import requests

BASE = os.environ.get("SMOKE_BASE", "http://127.0.0.1:8000").rstrip("/")
STUDENT = os.environ.get("SMOKE_STUDENT", "demo")
STUDENT_PW = os.environ.get("SMOKE_STUDENT_PASSWORD", "demo1234")
TEACHER = os.environ.get("SMOKE_TEACHER", "teacher01")
TEACHER_PW = os.environ.get("SMOKE_TEACHER_PASSWORD", "")
EXPECT_BACKEND = os.environ.get("SMOKE_EXPECT_BACKEND", "functiongraph")

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))


def login(user, password):
    session = requests.Session()
    resp = session.post(f"{BASE}/api/auth/login", json={"name": user, "password": password}, timeout=20)
    check(f"登录 {user}", resp.status_code == 200 and resp.json().get("ok"),
          f"HTTP {resp.status_code}")
    return session


def get(session, path, name, expect=200):
    resp = session.get(f"{BASE}{path}", timeout=20)
    check(name, resp.status_code == expect, f"HTTP {resp.status_code}")
    return resp


def post(session, path, body, name, expect=200, timeout=120):
    resp = session.post(f"{BASE}{path}", json=body, timeout=timeout)
    check(name, resp.status_code == expect, f"HTTP {resp.status_code} {resp.text[:120]}")
    return resp


def sse_chat(session, message, exercise_id=None):
    sid = session.post(f"{BASE}/api/sessions", json={"title": "smoke"}, timeout=20).json()["session"]["id"]
    payload = {"session_id": sid, "message": message, "edu_role": "tutor"}
    if exercise_id:
        payload["edu_context"] = {"exercise_id": exercise_id}
    events = []
    with session.post(f"{BASE}/api/chat", json=payload, stream=True, timeout=120) as resp:
        check("AI 助教 SSE 建流", resp.status_code == 200, f"HTTP {resp.status_code}")
        for raw in resp.iter_lines():
            if not raw:
                continue
            line = raw.decode("utf-8", "replace")
            if not line.startswith("data: "):
                continue
            try:
                ev = json.loads(line[6:])
            except ValueError:
                continue
            events.append(ev)
            if ev.get("type") == "done":
                break
    session.delete(f"{BASE}/api/sessions/{sid}", timeout=20)
    content = "".join(ev.get("text", "") for ev in events if ev.get("type") == "content")
    stickers = [ev for ev in events if ev.get("type") == "sticker"]
    check("AI 助教有正文", bool(content.strip()), content[:80])
    check("AI 助教无表情包事件", not stickers, str(stickers[:2]))
    check("AI 助教正文无工具标签", "<tool_" not in content and "<tool_" not in str(events)[:5000])
    return content


def main():
    if not TEACHER_PW:
        print("缺少 SMOKE_TEACHER_PASSWORD")
        return 2

    guest = requests.Session()
    for path in ("/login", "/", "/study", "/study/practice/1", "/assistant"):
        resp = guest.get(f"{BASE}{path}", timeout=20)
        check(f"游客可打开 {path}", resp.status_code == 200, f"HTTP {resp.status_code}")
    check("游客不能看课程数据", guest.get(f"{BASE}/api/edu/courses", timeout=20).status_code == 401)
    resp = guest.get(f"{BASE}/class", timeout=20, allow_redirects=False)
    check("游客进班级要登录", resp.status_code in (302, 303), f"HTTP {resp.status_code}")
    check("游客不能提交", guest.post(f"{BASE}/api/edu/attempts",
                                    json={"exercise_id": 1, "answer": "A"}, timeout=20).status_code == 401)

    student = login(STUDENT, STUDENT_PW)
    teacher = login(TEACHER, TEACHER_PW)

    for path in ("/", "/assistant", "/study", "/class"):
        resp = get(student, path, f"学生可打开 {path}")
        check(f"{path} 是 HTML", "text/html" in resp.headers.get("content-type", ""))

    get(teacher, "/teacher", "教师可打开 /teacher")
    get(teacher, "/admin", "教师可打开 /admin 新后台")
    get(teacher, "/api/edu/admin/content", "后台内容树")
    me = get(student, "/api/auth/me", "当前用户").json()["user"]
    check("能拿到邀请码", bool(me.get("invite_code")), str(me.get("invite_code")))
    check("邀请码可复制", len(me.get("invite_code") or "") >= 4)
    courses = get(student, "/api/edu/courses", "课程列表").json()
    check("有课程", len(courses.get("courses") or []) >= 1)
    course_id = courses["courses"][0]["id"]
    outline = get(student, f"/api/edu/courses/{course_id}/outline", "课程大纲").json()
    exercises = [ex for ch in outline["course"]["chapters"] for ex in ch["exercises"]]
    check("20 道题", len(exercises) == 20, str(len(exercises)))
    exercise_id = exercises[0]["id"]
    get(student, f"/api/edu/exercises/{exercise_id}", "题面")
    get(student, "/api/edu/exercises/13", "代码题面")

    ex13 = get(student, "/api/edu/exercises/13", "代码题面").json()["exercise"]
    check("题面带下一题", ex13.get("next_id") == 14, str(ex13.get("next_id")))
    run = post(student, "/api/edu/run",
               {"exercise_id": 13, "code": "import sys\nprint(' '.join(sys.stdin.read().split()))\n"},
               "运行样例").json()["result"]
    check("判题后端", run.get("backend") == EXPECT_BACKEND, str(run.get("backend")))
    check("样例通过", run.get("verdict") == "pass", str(run.get("verdict")))

    fail = post(student, "/api/edu/attempts",
                {"exercise_id": 13, "code": "import sys\nprint('bad')\n", "duration_ms": 30000},
                "提交错误代码", timeout=180).json()
    check("错误代码判 fail", fail.get("verdict") == "fail", str(fail.get("verdict")))
    check("Grader 有错因", bool(fail.get("error_class")), str(fail.get("error_class")))
    check("Grader 无工具标签", "<tool_" not in (fail.get("evidence") or ""))
    attempt_id = fail.get("attempt_id")
    get(student, f"/api/edu/attempts/{attempt_id}", "提交详情")
    analysis = post(student, f"/api/edu/attempts/{attempt_id}/analysis", {},
                    "AI 深度解析", timeout=180).json()
    check("深度解析有正文", len((analysis.get("analysis") or "")) > 100,
          str(len(analysis.get("analysis") or "")))

    for level in (1, 2, 3):
        hint = post(student, "/api/edu/hint", {"exercise_id": exercise_id, "level": level},
                    f"提示 {level}", timeout=90).json()
        check(f"提示 {level} 有正文", bool((hint.get("hint") or "").strip()))
        check(f"提示 {level} 无工具标签", "<tool_" not in (hint.get("hint") or ""))

    profile = get(student, "/api/edu/me/profile", "学情").json()
    check("学情有掌握度", bool(profile.get("mastery")))
    get(student, "/api/edu/me/plan", "学习计划")

    classes = get(student, "/api/edu/classes/mine", "我的班级").json()
    check("学生在班级里", bool(classes.get("classes")))
    class_id = classes["classes"][0]["id"]
    get(student, f"/api/edu/classes/{class_id}", "班级详情")
    get(student, f"/api/edu/classes/{class_id}/assignments", "班级作业")
    get(student, f"/api/edu/classes/{class_id}/leaderboard", "班级排行")

    # 自由作业 + 撤回
    free = post(teacher, f"/api/edu/classes/{class_id}/assignments",
                {"title": "冒烟自由作业", "exercise_ids": [],
                 "description": "阅读材料：任意内容"}, "教师发自由作业", timeout=30).json()
    free_id = free["assignment"]["id"]
    student_assignments = get(student, f"/api/edu/classes/{class_id}/assignments", "学生看作业").json()["assignments"]
    check("学生能看到自由作业", any(a["id"] == free_id for a in student_assignments))
    withdrawn = teacher.delete(f"{BASE}/api/edu/classes/{class_id}/assignments/{free_id}", timeout=20)
    check("教师撤回作业", withdrawn.status_code == 200)
    after = get(student, f"/api/edu/classes/{class_id}/assignments", "撤回后学生看作业").json()["assignments"]
    check("撤回后学生看不到", all(a["id"] != free_id for a in after))
    get(student, "/api/edu/teacher/classes", "学生访问教师接口应 403", expect=403)

    for path in ("/api/edu/teacher/classes", f"/api/edu/teacher/classes/{class_id}/overview",
                 f"/api/edu/teacher/classes/{class_id}/heatmap",
                 f"/api/edu/teacher/classes/{class_id}/students"):
        get(teacher, path, f"教师接口 {path}")

    health = get(student, "/api/edu/health", "健康检查").json()["services"]
    check("模型已配置", health["model"]["configured"])
    check("OBS 正常", health["obs"].get("ok"), str(health["obs"]))
    check("FunctionGraph 正常", health["functiongraph"].get("ok"), str(health["functiongraph"]))

    sse_chat(student, "用一句话解释什么是二叉树", exercise_id=13)
    sse_chat(student, "先别给答案，提示我一下前序遍历怎么写")

    failed = [name for name, ok, _ in results if not ok]
    print("\n===== 汇总 =====")
    print(f"{len(results) - len(failed)}/{len(results)} 通过")
    if failed:
        print("失败项：")
        for name in failed:
            print(" -", name)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
