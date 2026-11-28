#!/usr/bin/env python3
"""灌入课程内容 + 演示班级 + 8 名假学生 + 一批提交记录。

用法（在仓库根目录）：
    python scripts/seed_course.py
    python scripts/seed_course.py --reset       # 清掉演示提交再灌
"""
import argparse
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from deck import auth, db  # noqa: E402
from deck.edu import config, content, mastery  # noqa: E402
from deck.edu.store import EduStore  # noqa: E402

STUDENTS = [
    (1001, "student01", "张三", 0.86),
    (1002, "student02", "李四", 0.72),
    (1003, "student03", "王五", 0.64),
    (1004, "student04", "赵六", 0.58),
    (1005, "student05", "陈七", 0.79),
    (1006, "student06", "周八", 0.46),
    (1007, "student07", "吴九", 0.68),
    (1008, "student08", "郑十", 0.52),
]
ERRORS_CODE = ["边界条件", "概念混淆", "复杂度", "语法", "审题", "数据结构选择"]


def teacher_id() -> int:
    with db.cursor() as conn:
        row = conn.execute("SELECT id FROM users WHERE name = 'teacher01'").fetchone()
        if row:
            return int(row["id"])
        row = conn.execute("SELECT id FROM users WHERE is_admin = 1 ORDER BY id LIMIT 1").fetchone()
        return int(row["id"]) if row else 1


def ensure_student(name: str, password: str) -> int:
    with db.cursor() as conn:
        row = conn.execute("SELECT id FROM users WHERE name = ?", (name,)).fetchone()
        if row:
            return int(row["id"])
    user, err = auth.create_user(name, password, invited_by="seed", note="演示学生")
    if err or not user:
        raise SystemExit(f"创建学生 {name} 失败：{err}")
    return int(user["id"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="先清掉演示提交")
    parser.add_argument("--password", default="demo1234", help="演示学生密码")
    args = parser.parse_args()

    db.init()
    store = EduStore().init()
    store.upsert_content(content.COURSE, content.CHAPTER, content.EXERCISES)
    tid = teacher_id()
    store.ensure_class(config.DEMO_CLASS_ID, config.DEMO_CLASS_NAME,
                       content.COURSE["id"], teacher_user_id=tid, term="2026-2027")
    # 演示用固定班级码，方便现场让学生加入
    with store.conn() as conn:
        conn.execute("UPDATE classes SET invite_code = 'CM2026' WHERE id = ?",
                     (config.DEMO_CLASS_ID,))

    users = []
    for _, name, display, skill in STUDENTS:
        uid = ensure_student(name, args.password)
        store.enroll(config.DEMO_CLASS_ID, uid, "student", display)
        users.append((uid, display, skill))

    if args.reset:
        store.reset_demo_attempts(config.DEMO_CLASS_ID)

    rng = random.Random(20261128)
    count = 0
    for uid, display, skill in users:
        for exercise in content.EXERCISES:
            if exercise["type"] == "analysis":
                verdict, score, failed = "submitted", 0.0, 0
                error_class = ""
            else:
                ok = rng.random() < skill
                if exercise["type"] == "code":
                    verdict = "pass" if ok else "fail"
                    score = 1.0 if ok else round(rng.uniform(0.0, 0.6), 2)
                    failed = 0 if ok else rng.randint(1, 3)
                    error_class = "" if ok else rng.choice(ERRORS_CODE)
                else:
                    verdict = "pass" if ok else "fail"
                    score = 1.0 if ok else 0.0
                    failed = 0 if ok else 1
                    error_class = "" if ok else rng.choice(["概念混淆", "审题"])
            store.create_attempt(
                user_id=uid,
                exercise_id=exercise["id"],
                answer="",
                verdict=verdict,
                score=score,
                failed_cases=failed,
                error_class=error_class,
                judge_ms=rng.randint(80, 900) if exercise["type"] == "code" else 0,
                hint_level=rng.choice([0, 0, 0, 1, 2]) if exercise["type"] == "code" else 0,
                duration_ms=rng.randint(20000, 240000),
            )
            if exercise["type"] != "analysis":
                mastery.apply_attempt(store, uid, exercise, verdict,
                                      hint_level=0)
            count += 1
        store.record_event(uid, "seed", {"class_id": config.DEMO_CLASS_ID})

    print(f"OK：课程 {content.COURSE['name']}，题目 {len(content.EXERCISES)}，"
          f"班级 {config.DEMO_CLASS_NAME}（id={config.DEMO_CLASS_ID}），"
          f"学生 {len(users)}，提交 {count}，教师 user_id={tid}")
    print(f"演示学生账号：student01~student08，密码：{args.password}")


if __name__ == "__main__":
    main()
