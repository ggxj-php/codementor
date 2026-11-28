"""教育域存储测试。"""
import pytest

from deck.edu.store import EduStore

COURSE = {"id": 1, "name": "数据结构与算法", "description": "测试课程", "kb_prefix": "ds-tree"}
CHAPTER = {"id": 1, "course_id": 1, "title": "第 3 章 树与二叉树", "order_no": 3,
           "kp_tags": ["树的基本概念", "二叉树遍历"]}
EXERCISES = [
    {
        "id": 1, "type": "choice", "title": "第 i 层最多几个节点",
        "stem": "二叉树第 i 层最多有多少个节点？",
        "options": ["A. 2^(i-1)", "B. 2^i", "C. i", "D. 2i"],
        "answer": "A", "difficulty": 1, "kp_tags": ["树的基本概念"],
        "source_ref": "lecture.md#3.1", "explanation": "第 i 层最多 2^(i-1) 个节点。",
    },
    {
        "id": 13, "type": "code", "title": "前序遍历",
        "stem": "读入层序树，输出前序。",
        "starter_code": "def solve(root):\n    return []\n",
        "sample_tests": [{"input": "1 2 3", "expected": "1 2 3"}],
        "hidden_tests": [{"input": "1 null 2", "expected": "1 2"},
                         {"input": "null", "expected": ""}],
        "difficulty": 2, "kp_tags": ["二叉树遍历"],
        "source_ref": "lecture.md#3.2", "explanation": "先访问根，再左、右。",
    },
]


@pytest.fixture()
def store(tmp_path):
    s = EduStore(str(tmp_path / "edu.db")).init()
    s.upsert_content(COURSE, CHAPTER, EXERCISES)
    s.ensure_class(1, "测试班", 1, teacher_user_id=9)
    s.enroll(1, 1, "student", "张三")
    return s


def test_course_list_and_outline(store):
    courses = store.list_courses(1)
    assert len(courses) == 1
    assert courses[0]["name"] == "数据结构与算法"
    assert courses[0]["total_exercises"] == 2
    assert courses[0]["progress"] == 0

    outline = store.outline(1, 1)
    assert outline["chapters"][0]["title"] == "第 3 章 树与二叉树"
    assert [e["status"] for e in outline["chapters"][0]["exercises"]] == ["todo", "todo"]


def test_exercise_does_not_expose_hidden_tests(store):
    ex = store.get_exercise(13)
    assert ex["type"] == "code"
    assert ex["sample_tests"] == [{"input": "1 2 3", "expected": "1 2 3"}]
    assert "hidden_tests" not in ex
    assert "answer" not in ex

    hidden = store.get_tests(13, sample=False)
    assert len(hidden) == 2


def test_attempts_and_status(store):
    aid = store.create_attempt(1, 13, "def solve(root): ...", "fail", 0.3, 1,
                               "边界条件", 120, 1, 30000)
    assert aid > 0
    assert store.get_attempt(aid)["verdict"] == "fail"
    assert store.list_attempts(1)[0]["title"] == "前序遍历"
    assert store.has_passed(1, 13) is False

    store.create_attempt(1, 13, "def solve(root): return preorder(root)", "pass", 1.0, 0,
                         "", 80, 0, 20000)
    assert store.has_passed(1, 13) is True
    assert store.list_courses(1)[0]["progress"] == 0.5
    assert store.outline(1, 1)["chapters"][0]["exercises"][1]["status"] == "passed"


def test_mastery_upsert(store):
    store.upsert_mastery(1, "二叉树遍历", 0.4, 1)
    store.upsert_mastery(1, "二叉树遍历", 0.6, 2)
    assert store.get_mastery_map(1)["二叉树遍历"] == 0.6
    assert store.get_mastery(1)[0]["attempts"] == 2


def test_class_dashboard(store):
    store.ensure_class(1, "计科 2024-1", 1, teacher_user_id=9)
    store.enroll(1, 1, "student", "张三")
    store.enroll(1, 2, "student", "李四")
    store.create_attempt(1, 13, "x", "fail", 0.2, 2, "边界条件", 100, 2, 60000)
    store.create_attempt(1, 13, "y", "pass", 1.0, 0, "", 90, 0, 30000)
    store.create_attempt(2, 1, "Z", "fail", 0.0, 1, "概念混淆", 50, 1, 20000)
    store.upsert_mastery(1, "二叉树遍历", 0.7, 2)
    store.upsert_mastery(2, "树的基本概念", 0.2, 1)

    overview = store.class_overview(1)
    assert overview["students"] == 2
    assert overview["submissions"] == 3
    assert overview["pass_rate"] == pytest.approx(1 / 3, abs=0.01)
    assert {w["exercise_id"] for w in overview["top_wrong"]} == {1, 13}
    assert {e["error_class"] for e in overview["error_class_dist"]} == {"边界条件", "概念混淆"}

    heatmap = store.class_heatmap(1)
    assert heatmap["kps"] == ["树的基本概念", "二叉树遍历"]
    assert len(heatmap["students"]) == 2
    assert len(heatmap["students"][0]["cells"]) == 2

    students = store.class_students(1)
    assert {s["name"] for s in students} == {"张三", "李四"}
    zhang = next(s for s in students if s["name"] == "张三")
    assert zhang["done"] == 1 and zhang["total"] == 2


def test_reset_demo_attempts(store):
    store.ensure_class(1, "计科 2024-1", 1)
    store.enroll(1, 1, "student", "张三")
    store.create_attempt(1, 13, "x", "fail", 0.0, 1, "", 0, 0, 0)
    store.upsert_mastery(1, "二叉树遍历", 0.3, 1)
    store.reset_demo_attempts(1)
    assert store.list_attempts(1) == []
    assert store.get_mastery(1) == []


def test_adjacent_exercises(store):
    assert store.adjacent_exercises(1) == {"prev_id": None, "next_id": 13}
    assert store.adjacent_exercises(13) == {"prev_id": 1, "next_id": None}
