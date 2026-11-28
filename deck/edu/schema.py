"""教育域表结构（开发用 SQLite；字段与 GaussDB 版本保持一致）。

GaussDB 版本见 `docs/design/`：类型换成等价类型即可；本文件只给开发库。
"""
SCHEMA = """
CREATE TABLE IF NOT EXISTS courses (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    description TEXT,
    kb_prefix   TEXT,
    owner_user_id INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS chapters (
    id        INTEGER PRIMARY KEY,
    course_id INTEGER NOT NULL,
    title     TEXT NOT NULL,
    order_no  INTEGER NOT NULL,
    kp_tags   TEXT
);

CREATE TABLE IF NOT EXISTS exercises (
    id           INTEGER PRIMARY KEY,
    chapter_id   INTEGER NOT NULL,
    type         TEXT NOT NULL,
    title        TEXT NOT NULL,
    stem         TEXT NOT NULL,
    options      TEXT,
    answer       TEXT,
    starter_code TEXT,
    explanation  TEXT,
    difficulty   INTEGER DEFAULT 2,
    kp_tags      TEXT,
    source_ref   TEXT,
    attachment_url  TEXT,
    attachment_name TEXT,
    attachment_type TEXT,
    language     TEXT DEFAULT 'python',
    is_public    INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS exercise_tests (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    exercise_id INTEGER NOT NULL,
    input       TEXT DEFAULT '',
    expected    TEXT DEFAULT '',
    is_sample   INTEGER DEFAULT 0,
    order_no    INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_tests_exercise ON exercise_tests(exercise_id);

CREATE TABLE IF NOT EXISTS classes (
    id              INTEGER PRIMARY KEY,
    name            TEXT NOT NULL,
    course_id       INTEGER NOT NULL,
    teacher_user_id INTEGER,
    term            TEXT
);

CREATE TABLE IF NOT EXISTS enrollments (
    class_id     INTEGER NOT NULL,
    user_id      INTEGER NOT NULL,
    role         TEXT DEFAULT 'student',
    display_name TEXT,
    PRIMARY KEY (class_id, user_id)
);

CREATE TABLE IF NOT EXISTS attempts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL,
    exercise_id  INTEGER NOT NULL,
    answer       TEXT,
    verdict      TEXT,
    score        REAL DEFAULT 0,
    failed_cases INTEGER DEFAULT 0,
    error_class  TEXT,
    judge_ms     INTEGER DEFAULT 0,
    hint_level   INTEGER DEFAULT 0,
    duration_ms  INTEGER DEFAULT 0,
    ai_suspicion REAL DEFAULT 0,
    ai_suspicion_detail TEXT,
    created_at   REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_attempts_user ON attempts(user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_attempts_exercise ON attempts(exercise_id);

CREATE TABLE IF NOT EXISTS mastery (
    user_id    INTEGER NOT NULL,
    kp         TEXT NOT NULL,
    score      REAL DEFAULT 0,
    attempts   INTEGER DEFAULT 0,
    updated_at REAL,
    PRIMARY KEY (user_id, kp)
);

CREATE TABLE IF NOT EXISTS learning_events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    payload    TEXT,
    ts         REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS assignments (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    class_id     INTEGER NOT NULL,
    title        TEXT NOT NULL,
    exercise_ids TEXT NOT NULL,
    due_at       REAL,
    created_by   INTEGER,
    created_at   REAL NOT NULL,
    description  TEXT,
    questions    TEXT,
    kind         TEXT DEFAULT 'homework',
    duration_minutes INTEGER DEFAULT 0,
    start_at     REAL,
    status       TEXT DEFAULT 'published',
    ai_grade     INTEGER DEFAULT 0,
    ai_strictness INTEGER DEFAULT 3,
    no_paste     INTEGER DEFAULT 0,
    warn_switch  INTEGER DEFAULT 0,
    switch_limit INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS exam_submissions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    assignment_id INTEGER NOT NULL,
    user_id       INTEGER NOT NULL,
    started_at    REAL,
    submitted_at  REAL,
    answers       TEXT,
    details       TEXT,
    score         REAL,
    status        TEXT DEFAULT 'doing',
    forced        INTEGER DEFAULT 0,
    forced_reason TEXT,
    UNIQUE(assignment_id, user_id)
);

CREATE TABLE IF NOT EXISTS assignment_answers (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    assignment_id INTEGER NOT NULL,
    user_id       INTEGER NOT NULL,
    answers       TEXT,
    score         REAL,
    created_at    REAL,
    UNIQUE(assignment_id, user_id)
);
CREATE INDEX IF NOT EXISTS idx_assignments_class ON assignments(class_id);

CREATE TABLE IF NOT EXISTS eval_runs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT,
    metrics    TEXT,
    created_at REAL NOT NULL
);
"""
