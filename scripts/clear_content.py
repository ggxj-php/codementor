#!/usr/bin/env python3
"""清空题库/课程/班级/提交数据，保留用户账号。

用于把写死的示例题库删掉，交给老师自己建课、出题。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from deck.edu.store import EduStore  # noqa: E402

TABLES = (
    "assignment_answers", "assignments", "attempts", "mastery",
    "learning_events", "exercise_tests", "exercises", "chapters",
    "enrollments", "classes", "courses", "eval_runs",
)


def main():
    store = EduStore().init()
    with store.conn() as conn:
        for table in TABLES:
            try:
                conn.execute(f"DELETE FROM {table}")
            except Exception as exc:                 # noqa: BLE001
                print(f"skip {table}: {exc}")
    print("已清空课程/题库/班级/提交数据（用户账号保留）")


if __name__ == "__main__":
    main()
