"""三角色 Agent 测试：结构化输出 + 非法 JSON 回退。"""
import json

from deck.edu import agents, content

CODE_EX = next(e for e in content.EXERCISES if e["id"] == 13)


def fake_llm(text):
    def _call(messages, max_tokens=0):
        return text
    return _call


def test_prompt_has_no_sticker_rule():
    prompt = agents.build_system_prompt("tutor", CODE_EX)
    assert "不要使用表情包" in prompt
    assert CODE_EX["title"] in prompt


def test_diagnose_parses_json():
    payload = json.dumps({
        "verdict": "fail", "error_class": "边界条件",
        "evidence": "第 2 行", "fix_hint": "处理空树",
        "kp_tags": ["二叉树遍历"], "confidence": 0.8,
    }, ensure_ascii=False)
    result = agents.diagnose(CODE_EX, {"verdict": "fail", "stderr": "TypeError"},
                             {"answer": "def solve(root): ..."}, llm=fake_llm(payload))
    assert result["error_class"] == "边界条件"
    assert result["fix_hint"] == "处理空树"


def test_diagnose_bad_json_falls_back():
    result = agents.diagnose(CODE_EX, {"verdict": "fail", "stderr": "SyntaxError: bad"},
                             {"answer": "x"}, llm=fake_llm("不是 JSON"))
    assert result["error_class"] in agents.ERROR_CLASSES


def test_plan_uses_valid_exercise_ids():
    exercises = [{"id": e["id"], "title": e["title"], "kp_tags": e.get("kp_tags", [])}
                 for e in content.EXERCISES]
    plan = agents.make_plan([], [], exercises, llm=fake_llm("坏输出"))
    ids = {e["id"] for e in exercises}
    assert plan["next_exercises"]
    assert all(item["id"] in ids for item in plan["next_exercises"])


def test_clean_llm_text_removes_tool_tags():
    raw = '<tool_search>{"query":"树"}</tool_search>先想想：根节点有几个孩子？'
    assert agents.clean_llm_text(raw) == "先想想：根节点有几个孩子？"


def test_hint_falls_back_when_only_tool_tag():
    data = agents.hint(CODE_EX, 1, llm=fake_llm('<tool_search>{"query":"树"}</tool_search>'))
    assert "<tool_search>" not in data["hint"]
    assert data["hint"]
