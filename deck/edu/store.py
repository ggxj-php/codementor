"""教育域存储：课程 / 题库 / 提交 / 掌握度 / 班级看板。

开发用 SQLite（本文件）；比赛环境用 GaussDB 时保持同一组方法签名，
把 `conn()` 换成 GaussDB 连接即可（见 docs/design 的迁移说明）。
"""
import json
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from . import config
from .schema import SCHEMA

_AI_UPDATE_LOCK = threading.Lock()


def _now() -> float:
    return time.time()


def _dumps(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def _loads(value, default):
    if value is None or value == "":
        return default
    if isinstance(value, (list, dict)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def _kp_list(value) -> list:
    return _loads(value, [])


def _public_exercise(row) -> dict:
    row = dict(row)
    return {
        "id": row["id"],
        "chapter_id": row["chapter_id"],
        "type": row["type"],
        "title": row["title"],
        "stem": row["stem"],
        "options": _loads(row["options"], []),
        "starter_code": row["starter_code"] or "",
        "difficulty": row["difficulty"],
        "kp_tags": _kp_list(row["kp_tags"]),
        "source_ref": row["source_ref"],
        "attachment_url": row.get("attachment_url") or "",
        "attachment_name": row.get("attachment_name") or "",
        "attachment_type": row.get("attachment_type") or "",
        "language": row.get("language") or "python",
        "is_public": bool(row.get("is_public", 1)),
    }


_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _new_class_code(conn) -> str:
    for _ in range(30):
        code = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(6))
        if not conn.execute("SELECT 1 FROM classes WHERE invite_code = ?", (code,)).fetchone():
            return code
    raise RuntimeError("生成班级码失败")


class EduStore:
    def __init__(self, path: str | None = None):
        self.path = str(path or config.EDU_DB_PATH)

    # ---------- 连接 ----------

    @contextmanager
    def conn(self):
        if not config.is_sqlite():
            raise RuntimeError(
                "EDU_DB_BACKEND 不是 sqlite；GaussDB 适配见 docs/design（需要比赛环境连接串）"
            )
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init(self) -> "EduStore":
        with self.conn() as conn:
            conn.executescript(SCHEMA)
            self._migrate(conn)
        return self

    @staticmethod
    def _migrate(conn) -> None:
        """给老库补列（SQLite 没有 IF NOT EXISTS ADD COLUMN）。"""
        class_cols = {row["name"] for row in conn.execute("PRAGMA table_info(classes)")}
        attempt_cols = {row["name"] for row in conn.execute("PRAGMA table_info(attempts)")}
        if "ai_suspicion" not in attempt_cols:
            conn.execute("ALTER TABLE attempts ADD COLUMN ai_suspicion REAL DEFAULT 0")
        if "ai_suspicion_detail" not in attempt_cols:
            conn.execute("ALTER TABLE attempts ADD COLUMN ai_suspicion_detail TEXT")
        course_cols = {row["name"] for row in conn.execute("PRAGMA table_info(courses)")}
        if "owner_user_id" not in course_cols:
            conn.execute("ALTER TABLE courses ADD COLUMN owner_user_id INTEGER DEFAULT 0")
        # 老课程归属补到开课老师
        conn.execute(
            "UPDATE courses SET owner_user_id = ("
            " SELECT teacher_user_id FROM classes c WHERE c.course_id = courses.id ORDER BY c.id LIMIT 1"
            ") WHERE COALESCE(owner_user_id, 0) = 0"
        )
        exercise_cols = {row["name"] for row in conn.execute("PRAGMA table_info(exercises)")}
        for name, ddl in (
            ("attachment_url", "TEXT"),
            ("attachment_name", "TEXT"),
            ("attachment_type", "TEXT"),
            ("language", "TEXT DEFAULT 'python'"),
            ("is_public", "INTEGER DEFAULT 1"),
        ):
            if name not in exercise_cols:
                conn.execute(f"ALTER TABLE exercises ADD COLUMN {name} {ddl}")
        for name, ddl in (
            ("invite_code", "TEXT"),
            ("description", "TEXT"),
            ("created_at", "REAL"),
        ):
            if name not in class_cols:
                conn.execute(f"ALTER TABLE classes ADD COLUMN {name} {ddl}")
        enroll_cols = {row["name"] for row in conn.execute("PRAGMA table_info(enrollments)")}
        if "joined_at" not in enroll_cols:
            conn.execute("ALTER TABLE enrollments ADD COLUMN joined_at REAL")
        asg_cols = {row["name"] for row in conn.execute("PRAGMA table_info(assignments)")}
        if "description" not in asg_cols:
            conn.execute("ALTER TABLE assignments ADD COLUMN description TEXT")
        if "questions" not in asg_cols:
            conn.execute("ALTER TABLE assignments ADD COLUMN questions TEXT")
        for name, ddl in (
            ("kind", "TEXT DEFAULT 'homework'"),
            ("duration_minutes", "INTEGER DEFAULT 0"),
            ("start_at", "REAL"),
            ("status", "TEXT DEFAULT 'published'"),
            ("ai_grade", "INTEGER DEFAULT 0"),
            ("ai_strictness", "INTEGER DEFAULT 3"),
            ("no_paste", "INTEGER DEFAULT 0"),
            ("warn_switch", "INTEGER DEFAULT 0"),
            ("switch_limit", "INTEGER DEFAULT 0"),
        ):
            if name not in asg_cols:
                conn.execute(f"ALTER TABLE assignments ADD COLUMN {name} {ddl}")
        exam_cols = {row["name"] for row in conn.execute("PRAGMA table_info(exam_submissions)")}
        if "details" not in exam_cols:
            conn.execute("ALTER TABLE exam_submissions ADD COLUMN details TEXT")
        if "forced" not in exam_cols:
            conn.execute("ALTER TABLE exam_submissions ADD COLUMN forced INTEGER DEFAULT 0")
        if "forced_reason" not in exam_cols:
            conn.execute("ALTER TABLE exam_submissions ADD COLUMN forced_reason TEXT")
        for row in conn.execute("SELECT id FROM classes WHERE invite_code IS NULL OR invite_code = ''"):
            conn.execute("UPDATE classes SET invite_code = ? WHERE id = ?",
                         (_new_class_code(conn), row["id"]))

    # ---------- 内容 ----------

    def upsert_content(self, course: dict, chapter: dict, exercises: list) -> None:
        with self.conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO courses(id, name, description, kb_prefix) VALUES (?,?,?,?)",
                (course["id"], course["name"], course.get("description", ""), course.get("kb_prefix", "")),
            )
            conn.execute(
                "INSERT OR REPLACE INTO chapters(id, course_id, title, order_no, kp_tags) "
                "VALUES (?,?,?,?,?)",
                (chapter["id"], chapter.get("course_id", course["id"]), chapter["title"],
                 chapter.get("order_no", 0), _dumps(chapter.get("kp_tags", []))),
            )
            for item in exercises:
                conn.execute(
                    "INSERT OR REPLACE INTO exercises"
                    "(id, chapter_id, type, title, stem, options, answer, starter_code,"
                    " explanation, difficulty, kp_tags, source_ref) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        item["id"], chapter["id"], item["type"], item["title"], item["stem"],
                        _dumps(item.get("options") or []), item.get("answer", ""),
                        item.get("starter_code", ""), item.get("explanation", ""),
                        item.get("difficulty", 2), _dumps(item.get("kp_tags", [])),
                        item.get("source_ref", ""),
                    ),
                )
                self._replace_tests(conn, item)

    @staticmethod
    def _replace_tests(conn, item: dict) -> None:
        conn.execute("DELETE FROM exercise_tests WHERE exercise_id = ?", (item["id"],))
        order = 0
        for is_sample, key in ((1, "sample_tests"), (0, "hidden_tests")):
            for case in item.get(key) or []:
                conn.execute(
                    "INSERT INTO exercise_tests(exercise_id, input, expected, is_sample, order_no) "
                    "VALUES (?,?,?,?,?)",
                    (item["id"], case.get("input", ""), case.get("expected", ""), is_sample, order),
                )
                order += 1

    def course_ids_for_user(self, user_id: int) -> set:
        """学生：已加入班级对应的课程；教师：自己教的班级对应的课程。"""
        if not user_id:
            return set()
        with self.conn() as conn:
            rows = conn.execute(
                "SELECT DISTINCT course_id FROM classes WHERE teacher_user_id = ? "
                "UNION SELECT DISTINCT c.course_id FROM classes c "
                "JOIN enrollments e ON e.class_id = c.id WHERE e.user_id = ?",
                (user_id, user_id),
            ).fetchall()
            return {int(r["course_id"]) for r in rows if r["course_id"]}

    def can_access_course(self, user_id: int, course_id: int) -> bool:
        return int(course_id) in self.course_ids_for_user(user_id)

    def can_access_exercise(self, user_id: int, exercise_id: int) -> bool:
        with self.conn() as conn:
            row = conn.execute(
                "SELECT c.course_id FROM exercises x JOIN chapters c ON c.id = x.chapter_id "
                "WHERE x.id = ?", (exercise_id,)
            ).fetchone()
        return bool(row and self.can_access_course(user_id, row["course_id"]))

    def list_courses(self, user_id: int) -> list:
        if not user_id:
            return []
        allowed = self.course_ids_for_user(user_id)
        if not allowed:
            return []
        with self.conn() as conn:
            marks = ",".join("?" for _ in allowed)
            courses = [dict(r) for r in conn.execute(
                f"SELECT * FROM courses WHERE id IN ({marks}) ORDER BY id", tuple(allowed))]
            exam_passed = {k for k, v in self.exam_progress(user_id)["status"].items() if v == "passed"}
            for course in courses:
                course["chapters"] = conn.execute(
                    "SELECT COUNT(*) AS n FROM chapters WHERE course_id = ?", (course["id"],)
                ).fetchone()["n"]
                course["total_exercises"] = conn.execute(
                    "SELECT COUNT(*) AS n FROM exercises x JOIN chapters c ON c.id = x.chapter_id "
                    "WHERE c.course_id = ?", (course["id"],)
                ).fetchone()["n"]
                attempt_passed = {r["exercise_id"] for r in conn.execute(
                    "SELECT DISTINCT a.exercise_id FROM attempts a "
                    "JOIN exercises x ON x.id = a.exercise_id "
                    "JOIN chapters c ON c.id = x.chapter_id "
                    "WHERE c.course_id = ? AND a.user_id = ? AND a.verdict = 'pass'",
                    (course["id"], user_id),
                )}
                course_ex = {r["id"] for r in conn.execute(
                    "SELECT x.id FROM exercises x JOIN chapters c ON c.id = x.chapter_id "
                    "WHERE c.course_id = ?", (course["id"],)
                )}
                course["done_exercises"] = len(attempt_passed | (exam_passed & course_ex))
                total = course["total_exercises"] or 1
                course["progress"] = round(course["done_exercises"] / total, 3)
                course["mastery"] = self._avg_mastery(conn, user_id, course["id"])
        return courses

    @staticmethod
    def _avg_mastery(conn, user_id: int, course_id: int) -> float:
        # 知识点是 JSON 数组，SQL 里拆不方便；直接按课程题目取 kp 再查掌握度。
        kps = set()
        for row in conn.execute(
            "SELECT x.kp_tags FROM exercises x JOIN chapters c ON c.id = x.chapter_id "
            "WHERE c.course_id = ?", (course_id,)
        ):
            kps.update(_kp_list(row["kp_tags"]))
        if not kps:
            return 0.0
        scores = []
        for kp in kps:
            hit = conn.execute(
                "SELECT score FROM mastery WHERE user_id = ? AND kp = ?", (user_id, kp)
            ).fetchone()
            if hit:
                scores.append(hit["score"])
        return round(sum(scores) / len(scores), 3) if scores else 0.0

    def exam_progress(self, user_id: int) -> dict:
        """把考试/作业答卷里的题目也算进“做过/通过/错题本”。

        返回 {status: {exercise_id: "passed"|"attempted"},
              wrong: {exercise_id: {....}}}，同一题多次取最近一次。
        """
        status = {}
        wrong = {}
        with self.conn() as conn:
            rows = conn.execute(
                "SELECT s.assignment_id, s.details, s.answers, s.submitted_at, "
                "a.title, a.kind, a.exercise_ids, a.questions "
                "FROM exam_submissions s JOIN assignments a ON a.id = s.assignment_id "
                "WHERE s.user_id = ? AND s.status != 'doing' "
                "ORDER BY s.submitted_at DESC", (user_id,)
            ).fetchall()
            for row in rows:
                ids = _loads(row["exercise_ids"], [])
                details = _loads(row["details"], [])
                answers = _loads(row["answers"], [])
                for idx, detail in enumerate(details):
                    if idx >= len(ids):
                        continue
                    ex_id = int(ids[idx])
                    if ex_id in status:
                        continue
                    ok = bool(detail.get("ok"))
                    status[ex_id] = "passed" if ok else "attempted"
                    if ok or detail.get("pending"):
                        continue
                    ex = conn.execute("SELECT title, stem, type, options FROM exercises WHERE id = ?",
                                      (ex_id,)).fetchone()
                    if not ex:
                        continue
                    wrong[ex_id] = {
                        "exercise_id": ex_id,
                        "title": ex["title"],
                        "stem": ex["stem"],
                        "type": ex["type"],
                        "options": _loads(ex["options"], []),
                        "answer": answers[idx] if idx < len(answers) else "",
                        "score": round(float(detail.get("score") or 0), 3),
                        "assignment_id": row["assignment_id"],
                        "assignment_title": row["title"],
                        "kind": row["kind"],
                        "submitted_at": row["submitted_at"],
                    }
        return {"status": status, "wrong": wrong}

    def outline(self, course_id: int, user_id: int, include_private: bool = False) -> dict:
        with self.conn() as conn:
            course = conn.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()
            if not course:
                return {}
            chapters = []
            exam = self.exam_progress(user_id)["status"]
            for chapter in conn.execute(
                "SELECT * FROM chapters WHERE course_id = ? ORDER BY order_no, id", (course_id,)
            ):
                exercises = []
                sql = "SELECT * FROM exercises WHERE chapter_id = ?"
                if not include_private:
                    sql += " AND COALESCE(is_public, 1) = 1"
                for row in conn.execute(sql + " ORDER BY id", (chapter["id"],)):
                    status = "todo"
                    passed = conn.execute(
                        "SELECT 1 FROM attempts WHERE user_id = ? AND exercise_id = ? "
                        "AND verdict = 'pass' LIMIT 1", (user_id, row["id"])
                    ).fetchone()
                    tried = conn.execute(
                        "SELECT 1 FROM attempts WHERE user_id = ? AND exercise_id = ? LIMIT 1",
                        (user_id, row["id"]),
                    ).fetchone()
                    exam_status = exam.get(row["id"])
                    if passed or exam_status == "passed":
                        status = "passed"
                    elif tried or exam_status == "attempted":
                        status = "attempted"
                    exercises.append({
                        "id": row["id"],
                        "type": row["type"],
                        "title": row["title"],
                        "difficulty": row["difficulty"],
                        "kp_tags": _kp_list(row["kp_tags"]),
                        "is_public": bool(row["is_public"]) if "is_public" in row.keys() else True,
                        "status": status,
                    })
                chapters.append({
                    "id": chapter["id"],
                    "title": chapter["title"],
                    "order_no": chapter["order_no"],
                    "kp_tags": _kp_list(chapter["kp_tags"]),
                    "exercises": exercises,
                })
            return {"id": course["id"], "name": course["name"],
                    "description": course["description"], "chapters": chapters}

    def get_exercise(self, exercise_id: int, include_answer: bool = False) -> dict:
        with self.conn() as conn:
            row = conn.execute("SELECT * FROM exercises WHERE id = ?", (exercise_id,)).fetchone()
            if not row:
                return {}
            data = _public_exercise(row)
            data["sample_tests"] = self._tests(conn, exercise_id, sample=True)
            data["hint_levels"] = 3
            if include_answer:
                data["answer"] = row["answer"]
                data["explanation"] = row["explanation"]
            return data

    def get_tests(self, exercise_id: int, sample: bool | None = None) -> list:
        with self.conn() as conn:
            return self._tests(conn, exercise_id, sample)

    @staticmethod
    def _tests(conn, exercise_id: int, sample: bool | None = None) -> list:
        sql = "SELECT input, expected, is_sample FROM exercise_tests WHERE exercise_id = ?"
        args = [exercise_id]
        if sample is True:
            sql += " AND is_sample = 1"
        elif sample is False:
            sql += " AND is_sample = 0"
        sql += " ORDER BY order_no, id"
        return [{"input": r["input"], "expected": r["expected"]} for r in conn.execute(sql, args)]

    def adjacent_exercises(self, exercise_id: int) -> dict:
        with self.conn() as conn:
            row = conn.execute(
                "SELECT c.course_id FROM exercises x JOIN chapters c ON c.id = x.chapter_id "
                "WHERE x.id = ?", (exercise_id,)
            ).fetchone()
            if not row:
                return {"prev_id": None, "next_id": None}
            ids = [r["id"] for r in conn.execute(
                "SELECT x.id FROM exercises x JOIN chapters c ON c.id = x.chapter_id "
                "WHERE c.course_id = ? ORDER BY c.order_no, c.id, x.id", (row["course_id"],)
            )]
            try:
                index = ids.index(exercise_id)
            except ValueError:
                return {"prev_id": None, "next_id": None}
            return {
                "prev_id": ids[index - 1] if index > 0 else None,
                "next_id": ids[index + 1] if index + 1 < len(ids) else None,
            }

    def chapter_context(self, chapter_id: int) -> dict:
        with self.conn() as conn:
            row = conn.execute(
                "SELECT ch.id, ch.title, ch.kp_tags, co.id AS course_id, co.name AS course_name,"
                " co.description AS course_description FROM chapters ch "
                "JOIN courses co ON co.id = ch.course_id WHERE ch.id = ?",
                (chapter_id,),
            ).fetchone()
            return dict(row) if row else {}

    def chapter_of_exercise(self, exercise_id: int) -> dict:
        with self.conn() as conn:
            row = conn.execute(
                "SELECT c.* FROM chapters c JOIN exercises x ON x.chapter_id = c.id WHERE x.id = ?",
                (exercise_id,),
            ).fetchone()
            return dict(row) if row else {}

    # ---------- 提交 ----------

    def create_attempt(self, user_id: int, exercise_id: int, answer: str, verdict: str,
                       score: float, failed_cases: int, error_class: str,
                       judge_ms: int, hint_level: int, duration_ms: int,
                       ai_suspicion: float = 0, ai_suspicion_detail: str = "") -> int:
        with self.conn() as conn:
            cur = conn.execute(
                "INSERT INTO attempts(user_id, exercise_id, answer, verdict, score, failed_cases,"
                " error_class, judge_ms, hint_level, duration_ms, ai_suspicion,"
                " ai_suspicion_detail, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (user_id, exercise_id, answer, verdict, score, failed_cases, error_class,
                 judge_ms, hint_level, duration_ms, ai_suspicion, ai_suspicion_detail, _now()),
            )
            return int(cur.lastrowid)

    def get_attempt(self, attempt_id: int) -> dict:
        with self.conn() as conn:
            row = conn.execute("SELECT * FROM attempts WHERE id = ?", (attempt_id,)).fetchone()
            return dict(row) if row else {}

    def high_suspicion_attempts(self, class_id: int, threshold: float = 60,
                                limit: int = 30) -> list:
        with self.conn() as conn:
            cls = conn.execute("SELECT * FROM classes WHERE id = ?", (class_id,)).fetchone()
            if not cls:
                return []
            rows = conn.execute(
                "SELECT a.*, x.title, x.type FROM attempts a "
                "JOIN exercises x ON x.id = a.exercise_id "
                "JOIN chapters c ON c.id = x.chapter_id "
                "WHERE c.course_id = ? AND a.ai_suspicion >= ? "
                "ORDER BY a.ai_suspicion DESC, a.id DESC LIMIT ?",
                (cls["course_id"], threshold, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def list_attempts(self, user_id: int, limit: int = 20) -> list:
        with self.conn() as conn:
            rows = conn.execute(
                "SELECT a.*, x.title, x.type FROM attempts a JOIN exercises x ON x.id = a.exercise_id "
                "WHERE a.user_id = ? ORDER BY a.id DESC LIMIT ?",
                (user_id, limit),
            )
            return [dict(r) for r in rows]

    def has_passed(self, user_id: int, exercise_id: int) -> bool:
        with self.conn() as conn:
            row = conn.execute(
                "SELECT 1 FROM attempts WHERE user_id = ? AND exercise_id = ? AND verdict = 'pass' LIMIT 1",
                (user_id, exercise_id),
            ).fetchone()
            return bool(row)

    # ---------- 掌握度 ----------

    def upsert_mastery(self, user_id: int, kp: str, score: float, attempts: int) -> None:
        with self.conn() as conn:
            conn.execute(
                "INSERT INTO mastery(user_id, kp, score, attempts, updated_at) VALUES (?,?,?,?,?) "
                "ON CONFLICT(user_id, kp) DO UPDATE SET score = excluded.score, "
                "attempts = excluded.attempts, updated_at = excluded.updated_at",
                (user_id, kp, score, attempts, _now()),
            )

    def get_mastery(self, user_id: int) -> list:
        with self.conn() as conn:
            rows = conn.execute(
                "SELECT kp, score, attempts FROM mastery WHERE user_id = ? ORDER BY kp", (user_id,)
            )
            return [dict(r) for r in rows]

    def get_mastery_map(self, user_id: int) -> dict:
        return {item["kp"]: item["score"] for item in self.get_mastery(user_id)}

    def upsert_mastery_delta(self, user_id: int, kp: str, delta_score: float, new_score: float) -> None:
        with self.conn() as conn:
            row = conn.execute(
                "SELECT attempts FROM mastery WHERE user_id = ? AND kp = ?", (user_id, kp)
            ).fetchone()
            attempts = (row["attempts"] if row else 0) + 1
            conn.execute(
                "INSERT INTO mastery(user_id, kp, score, attempts, updated_at) VALUES (?,?,?,?,?) "
                "ON CONFLICT(user_id, kp) DO UPDATE SET score = excluded.score, "
                "attempts = excluded.attempts, updated_at = excluded.updated_at",
                (user_id, kp, new_score, attempts, _now()),
            )

    def record_event(self, user_id: int, event_type: str, payload: dict | None = None) -> None:
        with self.conn() as conn:
            conn.execute(
                "INSERT INTO learning_events(user_id, event_type, payload, ts) VALUES (?,?,?,?)",
                (user_id, event_type, _dumps(payload or {}), _now()),
            )

    # ---------- 班级 / 看板 ----------

    def ensure_class(self, class_id: int, name: str, course_id: int,
                     teacher_user_id: int | None = None, term: str = "") -> None:
        with self.conn() as conn:
            row = conn.execute("SELECT id, invite_code FROM classes WHERE id = ?", (class_id,)).fetchone()
            if row:
                conn.execute(
                    "UPDATE classes SET name=?, course_id=?, teacher_user_id=?, term=? WHERE id=?",
                    (name, course_id, teacher_user_id, term, class_id),
                )
                if not row["invite_code"]:
                    conn.execute("UPDATE classes SET invite_code=? WHERE id=?",
                                 (_new_class_code(conn), class_id))
            else:
                conn.execute(
                    "INSERT INTO classes(id, name, course_id, teacher_user_id, term, invite_code, created_at) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (class_id, name, course_id, teacher_user_id, term, _new_class_code(conn), _now()),
                )

    def create_class(self, name: str, course_id: int, teacher_user_id: int,
                     term: str = "", description: str = "") -> dict:
        with self.conn() as conn:
            code = _new_class_code(conn)
            cur = conn.execute(
                "INSERT INTO classes(name, course_id, teacher_user_id, term, invite_code, description, created_at) "
                "VALUES (?,?,?,?,?,?,?)",
                (name, course_id, teacher_user_id, term, code, description, _now()),
            )
            return {"id": int(cur.lastrowid), "name": name, "course_id": course_id,
                    "teacher_user_id": teacher_user_id, "term": term,
                    "invite_code": code, "description": description}

    def get_class(self, class_id: int) -> dict:
        with self.conn() as conn:
            row = conn.execute("SELECT * FROM classes WHERE id = ?", (class_id,)).fetchone()
            return dict(row) if row else {}

    def find_class_by_code(self, code: str) -> dict:
        code = (code or "").strip().upper()
        if not code:
            return {}
        with self.conn() as conn:
            row = conn.execute("SELECT * FROM classes WHERE invite_code = ?", (code,)).fetchone()
            return dict(row) if row else {}

    def join_class(self, code: str, user_id: int, display_name: str = "") -> dict:
        cls = self.find_class_by_code(code)
        if not cls:
            return {"ok": False, "error": "班级码不对，检查一下大小写"}
        with self.conn() as conn:
            exists = conn.execute(
                "SELECT 1 FROM enrollments WHERE class_id = ? AND user_id = ?",
                (cls["id"], user_id),
            ).fetchone()
            if not exists:
                conn.execute(
                    "INSERT INTO enrollments(class_id, user_id, role, display_name, joined_at) "
                    "VALUES (?,?,?,?,?)",
                    (cls["id"], user_id, "student", display_name or f"学生{user_id}", _now()),
                )
        return {"ok": True, "class": cls, "already": bool(exists)}

    def list_my_classes(self, user_id: int) -> list:
        with self.conn() as conn:
            rows = conn.execute(
                "SELECT * FROM classes WHERE teacher_user_id = ? ORDER BY id", (user_id,)
            ).fetchall()
            result = []
            for row in rows:
                item = dict(row)
                item["my_role"] = "teacher"
                item["student_count"] = conn.execute(
                    "SELECT COUNT(*) AS n FROM enrollments WHERE class_id = ? AND role = 'student'",
                    (row["id"],),
                ).fetchone()["n"]
                result.append(item)
            joined = conn.execute(
                "SELECT c.*, e.display_name, e.joined_at FROM classes c "
                "JOIN enrollments e ON e.class_id = c.id "
                "WHERE e.user_id = ? AND e.role = 'student' ORDER BY c.id", (user_id,)
            ).fetchall()
            for row in joined:
                item = dict(row)
                item["my_role"] = "student"
                item["student_count"] = conn.execute(
                    "SELECT COUNT(*) AS n FROM enrollments WHERE class_id = ? AND role = 'student'",
                    (row["id"],),
                ).fetchone()["n"]
                result.append(item)
            return result

    def class_detail(self, class_id: int) -> dict:
        cls = self.get_class(class_id)
        if not cls:
            return {}
        with self.conn() as conn:
            roster = [dict(r) for r in conn.execute(
                "SELECT user_id, role, display_name, joined_at FROM enrollments "
                "WHERE class_id = ? ORDER BY role DESC, user_id", (class_id,))]
        cls["roster"] = roster
        cls["student_count"] = sum(1 for r in roster if r["role"] == "student")
        cls["assignments"] = self.list_assignments(class_id, user_id=0, for_teacher=True)
        return cls

    def remove_student(self, class_id: int, user_id: int) -> bool:
        with self.conn() as conn:
            cur = conn.execute(
                "DELETE FROM enrollments WHERE class_id = ? AND user_id = ? AND role = 'student'",
                (class_id, user_id),
            )
            return cur.rowcount > 0

    def enroll(self, class_id: int, user_id: int, role: str = "student",
               display_name: str = "") -> None:
        with self.conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO enrollments(class_id, user_id, role, display_name, joined_at) "
                "VALUES (?,?,?,?,?)",
                (class_id, user_id, role, display_name or f"学生{user_id}", _now()),
            )

    def list_classes(self, teacher_user_id: int | None = None) -> list:
        with self.conn() as conn:
            if teacher_user_id:
                rows = conn.execute(
                    "SELECT * FROM classes WHERE teacher_user_id = ? OR teacher_user_id IS NULL "
                    "ORDER BY id", (teacher_user_id,)
                )
            else:
                rows = conn.execute("SELECT * FROM classes ORDER BY id")
            return [dict(r) for r in rows]

    def class_overview(self, class_id: int) -> dict:
        with self.conn() as conn:
            cls = conn.execute("SELECT * FROM classes WHERE id = ?", (class_id,)).fetchone()
            if not cls:
                return {}
            base = (
                "FROM attempts a JOIN enrollments e ON e.user_id = a.user_id AND e.class_id = ? "
                "WHERE e.role = 'student'"
            )
            agg = conn.execute(
                "SELECT COUNT(*) AS total, COALESCE(SUM(a.verdict = 'pass'), 0) AS passed, "
                "COALESCE(SUM(a.verdict IN ('pass','fail','error')), 0) AS graded, "
                "COALESCE(AVG(a.duration_ms), 0) AS avg_ms " + base,
                (class_id,),
            ).fetchone()
            students = conn.execute(
                "SELECT COUNT(*) AS n FROM enrollments WHERE class_id = ? AND role = 'student'",
                (class_id,),
            ).fetchone()["n"]
            week_ago = _now() - 7 * 86400
            active = conn.execute(
                "SELECT COUNT(DISTINCT a.user_id) AS n " + base + " AND a.created_at >= ?",
                (class_id, week_ago),
            ).fetchone()["n"]
            top_wrong = [
                {"exercise_id": r["exercise_id"], "title": r["title"], "wrong": r["wrong"]}
                for r in conn.execute(
                    "SELECT a.exercise_id, x.title, COUNT(*) AS wrong "
                    "FROM attempts a "
                    "JOIN enrollments e ON e.user_id = a.user_id AND e.class_id = ? "
                    "JOIN exercises x ON x.id = a.exercise_id "
                    "WHERE e.role = 'student' AND a.verdict IN ('fail','error') "
                    "GROUP BY a.exercise_id, x.title ORDER BY wrong DESC LIMIT 5",
                    (class_id,),
                )
            ]
            errors = [
                {"error_class": r["error_class"] or "未分类", "count": r["n"]}
                for r in conn.execute(
                    "SELECT a.error_class, COUNT(*) AS n "
                    "FROM attempts a JOIN enrollments e ON e.user_id = a.user_id AND e.class_id = ? "
                    "WHERE e.role = 'student' AND a.error_class IS NOT NULL AND a.error_class != '' "
                    "GROUP BY a.error_class ORDER BY n DESC",
                    (class_id,),
                )
            ]
            total = agg["total"] or 0
            return {
                "class_id": class_id,
                "class_name": cls["name"],
                "course_id": cls["course_id"],
                "students": students,
                "submissions": total,
                "pass_rate": round((agg["passed"] or 0) / (agg["graded"] or 1), 3) if total else 0.0,
                "avg_minutes": round((agg["avg_ms"] or 0) / 60000, 1),
                "active_students": active,
                "top_wrong": top_wrong,
                "error_class_dist": errors,
            }

    def class_heatmap(self, class_id: int) -> dict:
        with self.conn() as conn:
            cls = conn.execute("SELECT * FROM classes WHERE id = ?", (class_id,)).fetchone()
            if not cls:
                return {}
            kps = []
            for row in conn.execute(
                "SELECT x.kp_tags FROM exercises x JOIN chapters c ON c.id = x.chapter_id "
                "WHERE c.course_id = ?", (cls["course_id"],)
            ):
                for kp in _kp_list(row["kp_tags"]):
                    if kp not in kps:
                        kps.append(kp)
            students = []
            for row in conn.execute(
                "SELECT user_id, display_name FROM enrollments "
                "WHERE class_id = ? AND role = 'student' ORDER BY user_id", (class_id,)
            ):
                mastery = self.get_mastery_map(row["user_id"])
                students.append({
                    "user_id": row["user_id"],
                    "name": row["display_name"] or f"学生{row['user_id']}",
                    "cells": [round(mastery.get(kp, 0.0), 3) for kp in kps],
                })
            return {"class_id": class_id, "kps": kps, "students": students}

    def class_leaderboard(self, class_id: int, limit: int = 10) -> list:
        with self.conn() as conn:
            course_id = self._class_course(conn, class_id)
            total = conn.execute(
                "SELECT COUNT(*) AS n FROM exercises x JOIN chapters c ON c.id = x.chapter_id "
                "WHERE c.course_id = ?", (course_id,)
            ).fetchone()["n"]
            rows = []
            for stu in conn.execute(
                "SELECT user_id, display_name FROM enrollments "
                "WHERE class_id = ? AND role = 'student'", (class_id,)
            ):
                uid = stu["user_id"]
                passed = conn.execute(
                    "SELECT COUNT(DISTINCT a.exercise_id) AS n FROM attempts a "
                    "JOIN exercises x ON x.id = a.exercise_id JOIN chapters c ON c.id = x.chapter_id "
                    "WHERE a.user_id = ? AND a.verdict = 'pass' AND c.course_id = ?",
                    (uid, course_id),
                ).fetchone()["n"]
                mastery = self.get_mastery(uid)
                avg = round(sum(m["score"] for m in mastery) / len(mastery), 3) if mastery else 0.0
                rows.append({"user_id": uid,
                             "name": stu["display_name"] or f"学生{uid}",
                             "passed": passed, "total": total, "mastery": avg})
            rows.sort(key=lambda r: (-r["passed"], -r["mastery"]))
            return rows[:limit]

    def class_students(self, class_id: int) -> list:
        with self.conn() as conn:
            course_id = self._class_course(conn, class_id)
            result = []
            for row in conn.execute(
                "SELECT user_id, display_name FROM enrollments "
                "WHERE class_id = ? AND role = 'student' ORDER BY user_id", (class_id,)
            ):
                uid = row["user_id"]
                agg = conn.execute(
                    "SELECT COUNT(*) AS n, COALESCE(SUM(verdict = 'pass'), 0) AS passed, "
                    "MAX(created_at) AS last_ts FROM attempts WHERE user_id = ?", (uid,)
                ).fetchone()
                done = conn.execute(
                    "SELECT COUNT(DISTINCT a.exercise_id) AS n FROM attempts a "
                    "JOIN exercises x ON x.id = a.exercise_id JOIN chapters c ON c.id = x.chapter_id "
                    "WHERE a.user_id = ? AND a.verdict = 'pass' AND c.course_id = ?",
                    (uid, course_id),
                ).fetchone()["n"]
                total = conn.execute(
                    "SELECT COUNT(*) AS n FROM exercises x JOIN chapters c ON c.id = x.chapter_id "
                    "WHERE c.course_id = ?", (course_id,)
                ).fetchone()["n"]
                mastery = self.get_mastery(uid)
                avg = round(sum(m["score"] for m in mastery) / len(mastery), 3) if mastery else 0.0
                result.append({
                    "user_id": uid,
                    "name": row["display_name"] or f"学生{uid}",
                    "submissions": agg["n"],
                    "passed": agg["passed"],
                    "done": done,
                    "total": total,
                    "mastery": avg,
                    "last_active": agg["last_ts"],
                })
            return result

    # ---------- 内容管理（教师后台） ----------

    def course_owner_id(self, course_id: int) -> int:
        with self.conn() as conn:
            row = conn.execute("SELECT owner_user_id FROM courses WHERE id = ?",
                               (course_id,)).fetchone()
            return int(row["owner_user_id"] or 0) if row else 0

    def can_manage_course(self, user_id: int, course_id: int, is_admin: bool = False) -> bool:
        if is_admin:
            return True
        return self.course_owner_id(course_id) == int(user_id)

    def admin_content(self, owner_user_id: int = 0, is_admin: bool = False) -> list:
        with self.conn() as conn:
            result = []
            sql = "SELECT * FROM courses"
            args = ()
            if not is_admin and owner_user_id:
                sql += " WHERE owner_user_id = ?"
                args = (owner_user_id,)
            elif not is_admin:
                return []
            for course in conn.execute(sql + " ORDER BY id", args):
                item = dict(course)
                item["chapters"] = []
                for chapter in conn.execute(
                    "SELECT * FROM chapters WHERE course_id = ? ORDER BY order_no, id", (course["id"],)
                ):
                    ch = dict(chapter)
                    ch["exercises"] = [dict(r) for r in conn.execute(
                        "SELECT id, type, title, difficulty, kp_tags, is_public FROM exercises "
                        "WHERE chapter_id = ? ORDER BY id", (chapter["id"],))]
                    item["chapters"].append(ch)
                offering = conn.execute(
                    "SELECT id, invite_code FROM classes WHERE course_id = ? ORDER BY id LIMIT 1",
                    (course["id"],)
                ).fetchone()
                item["class_id"] = offering["id"] if offering else None
                item["invite_code"] = offering["invite_code"] if offering else ""
                result.append(item)
            return result

    def create_course(self, name: str, description: str = "", kb_prefix: str = "",
                      owner_user_id: int = 0) -> dict:
        with self.conn() as conn:
            cur = conn.execute(
                "INSERT INTO courses(name, description, kb_prefix, owner_user_id) VALUES (?,?,?,?)",
                (name, description, kb_prefix, int(owner_user_id or 0)),
            )
            return {"id": int(cur.lastrowid), "name": name, "description": description,
                    "owner_user_id": int(owner_user_id or 0)}

    def create_chapter(self, course_id: int, title: str, order_no: int = 0,
                       kp_tags: list | None = None) -> dict:
        with self.conn() as conn:
            if not int(order_no or 0):
                row = conn.execute(
                    "SELECT COALESCE(MAX(order_no), 0) + 1 AS n FROM chapters WHERE course_id = ?",
                    (course_id,),
                ).fetchone()
                order_no = int(row["n"] if row else 1)
            cur = conn.execute(
                "INSERT INTO chapters(course_id, title, order_no, kp_tags) VALUES (?,?,?,?)",
                (course_id, title, int(order_no or 1), _dumps(kp_tags or [])),
            )
            return {"id": int(cur.lastrowid), "course_id": course_id, "title": title}

    def create_exercise(self, chapter_id: int, type_: str, title: str, stem: str,
                        options: list | None = None, answer: str = "",
                        starter_code: str = "", explanation: str = "",
                        difficulty: int = 2, kp_tags: list | None = None,
                        source_ref: str = "", sample_tests: list | None = None,
                        hidden_tests: list | None = None, attachment_url: str = "",
                        attachment_name: str = "", attachment_type: str = "",
                        language: str = "python", is_public: bool = True) -> dict:
        item = {
            "id": 0, "type": type_, "title": title, "stem": stem,
            "options": options or [], "answer": answer,
            "starter_code": starter_code, "explanation": explanation,
            "difficulty": int(difficulty or 2), "kp_tags": kp_tags or [],
            "source_ref": source_ref,
            "sample_tests": sample_tests or [], "hidden_tests": hidden_tests or [],
            "attachment_url": attachment_url, "attachment_name": attachment_name,
            "attachment_type": attachment_type, "language": language or "python",
            "is_public": bool(is_public),
        }
        with self.conn() as conn:
            cur = conn.execute(
                "INSERT INTO exercises(chapter_id, type, title, stem, options, answer, starter_code,"
                " explanation, difficulty, kp_tags, source_ref, attachment_url, attachment_name,"
                " attachment_type, language, is_public) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (chapter_id, type_, title, stem, _dumps(item["options"]), answer, starter_code,
                 explanation, item["difficulty"], _dumps(item["kp_tags"]), source_ref,
                 attachment_url, attachment_name, attachment_type, language or "python",
                 1 if is_public else 0),
            )
            item["id"] = int(cur.lastrowid)
            self._replace_tests(conn, item)
            item.pop("sample_tests", None)
            item.pop("hidden_tests", None)
            return item

    def delete_exercise(self, exercise_id: int) -> bool:
        with self.conn() as conn:
            conn.execute("DELETE FROM exercise_tests WHERE exercise_id = ?", (exercise_id,))
            cur = conn.execute("DELETE FROM exercises WHERE id = ?", (exercise_id,))
            return cur.rowcount > 0

    def create_assignment(self, class_id: int, title: str, exercise_ids: list,
                          due_at: float | None = None, created_by: int | None = None,
                          description: str = "", questions: list | None = None,
                          kind: str = "homework", duration_minutes: int = 0,
                          start_at: float | None = None,
                          ai_grade: bool = False, ai_strictness: int = 3,
                          no_paste: bool = False, warn_switch: bool = False,
                          switch_limit: int = 0) -> dict:
        ids = [int(x) for x in exercise_ids if str(x).isdigit()]
        with self.conn() as conn:
            cur = conn.execute(
                "INSERT INTO assignments(class_id, title, exercise_ids, due_at, created_by, created_at,"
                " description, questions, kind, duration_minutes, start_at, status,"
                " ai_grade, ai_strictness, no_paste, warn_switch, switch_limit)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (class_id, title, _dumps(ids), due_at, created_by, _now(), description or "",
                 _dumps(questions or []), kind, int(duration_minutes or 0), start_at, "published",
                 1 if ai_grade else 0, int(ai_strictness or 3),
                 1 if no_paste else 0, 1 if warn_switch else 0, int(switch_limit or 0)),
            )
            return {"id": int(cur.lastrowid), "class_id": class_id, "title": title,
                    "exercise_ids": ids, "due_at": due_at, "description": description or "",
                    "questions": questions or [], "kind": kind,
                    "duration_minutes": int(duration_minutes or 0),
                    "start_at": start_at, "status": "published",
                    "ai_grade": bool(ai_grade), "ai_strictness": int(ai_strictness or 3),
                    "no_paste": bool(no_paste), "warn_switch": bool(warn_switch),
                    "switch_limit": int(switch_limit or 0)}

    def start_exam(self, assignment_id: int, user_id: int) -> dict:
        with self.conn() as conn:
            row = conn.execute(
                "SELECT * FROM exam_submissions WHERE assignment_id = ? AND user_id = ?",
                (assignment_id, user_id),
            ).fetchone()
            if row:
                return dict(row)
            cur = conn.execute(
                "INSERT INTO exam_submissions(assignment_id, user_id, started_at, status) "
                "VALUES (?,?,?,?)", (assignment_id, user_id, _now(), "doing"),
            )
            return {"id": int(cur.lastrowid), "assignment_id": assignment_id,
                    "user_id": user_id, "started_at": _now(), "submitted_at": None,
                    "answers": None, "score": None, "status": "doing"}

    def get_exam_submission(self, assignment_id: int, user_id: int) -> dict:
        with self.conn() as conn:
            row = conn.execute(
                "SELECT * FROM exam_submissions WHERE assignment_id = ? AND user_id = ?",
                (assignment_id, user_id),
            ).fetchone()
            if not row:
                return {}
            item = dict(row)
            item["answers"] = _loads(item.get("answers"), [])
            item["details"] = _loads(item.get("details"), [])
            item["forced"] = bool(item.get("forced"))
            return item

    def submit_exam(self, assignment_id: int, user_id: int, answers: list, score: float,
                    details: list | None = None, status: str = "submitted",
                    forced: bool = False, forced_reason: str = "") -> None:
        with self.conn() as conn:
            conn.execute(
                "INSERT INTO exam_submissions(assignment_id, user_id, started_at, submitted_at, answers, details, score, status, forced, forced_reason) "
                "VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT(assignment_id, user_id) DO UPDATE SET "
                "submitted_at = excluded.submitted_at, answers = excluded.answers, "
                "details = excluded.details, score = excluded.score, status = excluded.status, "
                "forced = excluded.forced, forced_reason = excluded.forced_reason",
                (assignment_id, user_id, _now(), _now(), _dumps(answers), _dumps(details or []),
                 score, status, 1 if forced else 0, forced_reason or ""),
            )

    def save_exam_draft(self, assignment_id: int, user_id: int, answers: list) -> None:
        with self.conn() as conn:
            conn.execute(
                "UPDATE exam_submissions SET answers = ? "
                "WHERE assignment_id = ? AND user_id = ? AND status = 'doing'",
                (_dumps(answers), assignment_id, user_id),
            )

    def update_attempt_ai(self, attempt_id: int, score: float, detail: str) -> None:
        with self.conn() as conn:
            conn.execute(
                "UPDATE attempts SET ai_suspicion = ?, ai_suspicion_detail = ? WHERE id = ?",
                (score, detail, attempt_id),
            )

    def update_exam_ai(self, assignment_id: int, user_id: int, index: int,
                       suspicion: dict) -> None:
        # 同一份答卷的多个代码题会并发分析，必须串行合并，否则后写覆盖先写
        with _AI_UPDATE_LOCK, self.conn() as conn:
            row = conn.execute(
                "SELECT details FROM exam_submissions WHERE assignment_id = ? AND user_id = ?",
                (assignment_id, user_id),
            ).fetchone()
            if not row:
                return
            details = _loads(row["details"], [])
            if not (0 <= index < len(details)):
                return
            item = details[index]
            item["ai_suspicion"] = suspicion.get("score", 0)
            item["ai_level"] = suspicion.get("level")
            item["ai_method"] = suspicion.get("method")
            item["ai_confidence"] = suspicion.get("confidence")
            item["ai_rule_score"] = suspicion.get("rule_score")
            item["ai_reasons"] = (suspicion.get("reasons") or [])[:5]
            item["ai_pending"] = False
            conn.execute(
                "UPDATE exam_submissions SET details = ? WHERE assignment_id = ? AND user_id = ?",
                (_dumps(details), assignment_id, user_id),
            )

    def delete_exam_submission(self, assignment_id: int, user_id: int) -> None:
        with self.conn() as conn:
            conn.execute(
                "DELETE FROM exam_submissions WHERE assignment_id = ? AND user_id = ?",
                (assignment_id, user_id),
            )

    def touch_exam_ai(self, assignment_id: int, user_id: int, index: int, ts: float) -> None:
        with _AI_UPDATE_LOCK, self.conn() as conn:
            row = conn.execute(
                "SELECT details FROM exam_submissions WHERE assignment_id = ? AND user_id = ?",
                (assignment_id, user_id)).fetchone()
            if not row:
                return
            details = _loads(row["details"], [])
            if 0 <= index < len(details):
                details[index]["ai_queued_at"] = ts
                conn.execute("UPDATE exam_submissions SET details = ? WHERE assignment_id = ? AND user_id = ?",
                             (_dumps(details), assignment_id, user_id))

    def update_exam_grading(self, assignment_id: int, user_id: int, details: list,
                            score: float, status: str = "graded") -> None:
        with self.conn() as conn:
            conn.execute(
                "UPDATE exam_submissions SET details = ?, score = ?, status = ? "
                "WHERE assignment_id = ? AND user_id = ?",
                (_dumps(details), score, status, assignment_id, user_id),
            )

    def list_exam_submissions(self, assignment_id: int) -> list:
        with self.conn() as conn:
            rows = [dict(r) for r in conn.execute(
                "SELECT * FROM exam_submissions WHERE assignment_id = ? ORDER BY submitted_at",
                (assignment_id,))]
        for item in rows:
            item["answers"] = _loads(item.get("answers"), [])
            item["details"] = _loads(item.get("details"), [])
            item["forced"] = bool(item.get("forced"))
        return rows

    def get_assignment(self, assignment_id: int) -> dict:
        with self.conn() as conn:
            row = conn.execute("SELECT * FROM assignments WHERE id = ?", (assignment_id,)).fetchone()
            if not row:
                return {}
            item = dict(row)
            item["exercise_ids"] = _loads(item.get("exercise_ids"), [])
            item["questions"] = _loads(item.get("questions"), [])
            return item

    def submit_assignment_answers(self, assignment_id: int, user_id: int,
                                  answers: list, score: float) -> None:
        with self.conn() as conn:
            conn.execute(
                "INSERT INTO assignment_answers(assignment_id, user_id, answers, score, created_at) "
                "VALUES (?,?,?,?,?) ON CONFLICT(assignment_id, user_id) DO UPDATE SET "
                "answers = excluded.answers, score = excluded.score, created_at = excluded.created_at",
                (assignment_id, user_id, _dumps(answers), score, _now()),
            )

    def get_assignment_answer(self, assignment_id: int, user_id: int) -> dict:
        with self.conn() as conn:
            row = conn.execute(
                "SELECT * FROM assignment_answers WHERE assignment_id = ? AND user_id = ?",
                (assignment_id, user_id),
            ).fetchone()
            if not row:
                return {}
            item = dict(row)
            item["answers"] = _loads(item.get("answers"), [])
            return item

    def update_assignment_settings(self, class_id: int, assignment_id: int, fields: dict) -> bool:
        allowed = ("title", "kind", "due_at", "duration_minutes", "description",
                   "ai_grade", "ai_strictness", "no_paste", "warn_switch", "switch_limit")
        cols, vals = [], []
        for key in allowed:
            if key in fields:
                cols.append(f"{key} = ?")
                vals.append(fields[key])
        if not cols:
            return False
        vals.extend([assignment_id, class_id])
        with self.conn() as conn:
            cur = conn.execute(
                f"UPDATE assignments SET {', '.join(cols)} WHERE id = ? AND class_id = ?", vals)
            return cur.rowcount > 0

    def delete_assignment(self, class_id: int, assignment_id: int) -> bool:
        with self.conn() as conn:
            conn.execute("DELETE FROM assignment_answers WHERE assignment_id = ?", (assignment_id,))
            conn.execute("DELETE FROM exam_submissions WHERE assignment_id = ?", (assignment_id,))
            cur = conn.execute(
                "DELETE FROM assignments WHERE id = ? AND class_id = ?", (assignment_id, class_id)
            )
            return cur.rowcount > 0

    def pending_assignments(self, user_id: int, course_id: int = 0) -> list:
        """当前学生未完成的作业/考试，按截止时间排序。"""
        with self.conn() as conn:
            rows = conn.execute(
                "SELECT e.class_id, c.course_id, co.name AS course "
                "FROM enrollments e JOIN classes c ON c.id = e.class_id "
                "JOIN courses co ON co.id = c.course_id "
                "WHERE e.user_id = ? AND e.role = 'student' "
                + ("AND c.course_id = ? " if course_id else "") +
                "ORDER BY e.class_id", ((user_id, course_id) if course_id else (user_id,))
            ).fetchall()
        items = []
        for row in rows:
            for a in self.list_assignments(row["class_id"], user_id=user_id):
                if a.get("submitted"):
                    continue
                items.append({
                    "id": a["id"],
                    "title": a["title"],
                    "kind": a.get("kind") or "homework",
                    "due_at": a.get("due_at"),
                    "class_id": row["class_id"],
                    "course_id": row["course_id"],
                    "course": row["course"],
                    "percent": a.get("percent") or 0,
                })
        items.sort(key=lambda x: (x["due_at"] is None, x["due_at"] or 0))
        return items[:12]

    def list_assignments(self, class_id: int, user_id: int = 0,
                         for_teacher: bool = False) -> list:
        with self.conn() as conn:
            rows = [dict(r) for r in conn.execute(
                "SELECT * FROM assignments WHERE class_id = ? ORDER BY id DESC", (class_id,))]
            students = [r["user_id"] for r in conn.execute(
                "SELECT user_id FROM enrollments WHERE class_id = ? AND role = 'student'", (class_id,))]
            result = []
            for row in rows:
                ids = _loads(row["exercise_ids"], [])
                titles = {}
                if ids:
                    marks = ",".join("?" for _ in ids)
                    for ex in conn.execute(f"SELECT id, title FROM exercises WHERE id IN ({marks})", ids):
                        titles[ex["id"]] = ex["title"]
                item = dict(row)
                item["exercise_ids"] = ids
                item["questions"] = _loads(item.get("questions"), [])
                item["question_count"] = len(item["questions"])
                item["exercises"] = [{"id": i, "title": titles.get(i, f"#{i}")} for i in ids]
                item["total"] = len(ids)
                if user_id:
                    passed = self._passed_ids(conn, user_id, ids)
                    item["passed"] = len(passed)
                    answer = conn.execute(
                        "SELECT score FROM assignment_answers WHERE assignment_id = ? AND user_id = ?",
                        (row["id"], user_id),
                    ).fetchone()
                    exam = conn.execute(
                        "SELECT score, status FROM exam_submissions WHERE assignment_id = ? AND user_id = ?",
                        (row["id"], user_id),
                    ).fetchone()
                    item["my_score"] = (exam["score"] if exam else None) if exam else (
                        answer["score"] if answer else None)
                    item["submitted"] = bool(exam and exam["status"] != "doing")
                    item["exam_status"] = exam["status"] if exam else None
                    total_items = len(ids) + item["question_count"]
                    done_items = len(passed) + (1 if answer else 0) * item["question_count"]
                    if item["submitted"]:
                        done_items = total_items
                    item["percent"] = round(done_items / total_items, 3) if total_items else 0.0
                if for_teacher:
                    done = 0
                    for uid in students:
                        exercises_done = bool(ids) and len(self._passed_ids(conn, uid, ids)) == len(ids)
                        answer_done = True
                        if item["question_count"]:
                            answer_done = bool(conn.execute(
                                "SELECT 1 FROM assignment_answers WHERE assignment_id = ? AND user_id = ?",
                                (row["id"], uid)).fetchone())
                        if exercises_done and answer_done:
                            done += 1
                    exam_done = conn.execute(
                        "SELECT COUNT(*) AS n FROM exam_submissions WHERE assignment_id = ? "
                        "AND status != 'doing'", (row["id"],)).fetchone()["n"]
                    item["answered_students"] = max(conn.execute(
                        "SELECT COUNT(*) AS n FROM assignment_answers WHERE assignment_id = ?",
                        (row["id"],)).fetchone()["n"], exam_done)
                    item["completed_students"] = max(done, exam_done)
                    item["student_count"] = len(students)
                result.append(item)
            return result

    @staticmethod
    def _passed_ids(conn, user_id: int, ids: list) -> set:
        if not ids:
            return set()
        marks = ",".join("?" for _ in ids)
        rows = conn.execute(
            f"SELECT DISTINCT exercise_id FROM attempts WHERE user_id = ? AND verdict = 'pass' "
            f"AND exercise_id IN ({marks})", (user_id, *ids)
        ).fetchall()
        return {r["exercise_id"] for r in rows}

    @staticmethod
    def _class_course(conn, class_id: int) -> int:
        row = conn.execute("SELECT course_id FROM classes WHERE id = ?", (class_id,)).fetchone()
        return row["course_id"] if row else 0

    def reset_demo_attempts(self, class_id: int) -> None:
        with self.conn() as conn:
            uids = [r["user_id"] for r in conn.execute(
                "SELECT user_id FROM enrollments WHERE class_id = ?", (class_id,)
            )]
            if not uids:
                return
            marks = ",".join("?" for _ in uids)
            conn.execute(f"DELETE FROM attempts WHERE user_id IN ({marks})", uids)
            conn.execute(f"DELETE FROM mastery WHERE user_id IN ({marks})", uids)
            conn.execute(f"DELETE FROM learning_events WHERE user_id IN ({marks})", uids)


def get_store(path: str | None = None) -> EduStore:
    return EduStore(path)
