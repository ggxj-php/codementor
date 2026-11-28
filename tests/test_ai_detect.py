from deck.edu.ai_detect import score_code

HUMAN = """n=int(input())
a=list(map(int,input().split()))
s=0
for i in range(n):
 s=s+a[i]
print(s)"""

AI = '''import sys


def solve() -> None:
    """Read integers and print their sum."""
    data = sys.stdin.read().split()
    if not data:
        return
    n = int(data[0])
    numbers = [int(x) for x in data[1:1 + n]]
    total = sum(numbers)
    print(total)


if __name__ == "__main__":
    solve()
'''


def test_ai_code_scores_higher_than_human_code():
    human = score_code(HUMAN)
    ai = score_code(AI)
    assert human["score"] < ai["score"]
    assert ai["level"] in ("medium", "high")
    assert ai["reasons"]


def test_tiny_snippet_is_not_flagged():
    result = score_code("print(1)")
    assert result["level"] == "low"
    assert result["score"] == 0


def test_llm_assisted_score_combines_rules_and_ai():
    from deck.edu.ai_detect import score_code_llm

    result = score_code_llm(
        AI, llm=lambda *a, **k: '{"score": 90, "confidence": 0.8, '
                               '"reasons": ["命名规范", "结构完整"]}')
    assert result["method"] == "rules+ai"
    assert result["ai_used"] is True
    assert result["ai_score"] == 90
    assert result["score"] >= 70


def test_llm_failure_falls_back_to_rules():
    from deck.edu.ai_detect import score_code_llm

    def broken(*args, **kwargs):
        raise RuntimeError("no model")

    result = score_code_llm(AI, llm=broken)
    assert result["method"] == "rules"
    assert result["ai_used"] is False


def test_generate_non_code_question_with_fake_llm():
    from deck.edu.agents import generate_question

    fake = ('{"title":"栈的特点","stem":"栈是什么？","options":["A. 先进先出",'
            '"B. 后进先出","C. 随机","D. 无序"],"answer":"B",'
            '"explanation":"栈后进先出","kp_tags":["栈"]}')
    question = generate_question("栈", qtype="choice", llm=lambda *a, **k: fake)
    assert question["type"] == "choice"
    assert question["answer"] == "B"
    assert len(question["options"]) == 4


def test_generation_prompt_includes_scope():
    from deck.edu.agents import generate_question

    seen = {}

    def fake(messages, **kwargs):
        seen["text"] = messages[0]["content"]
        return ('{"title":"t","stem":"s","options":["A. a","B. b"],'
                '"answer":"A","explanation":"","kp_tags":["k"]}')

    generate_question("主题", qtype="choice", scope="课程《计算机组成原理》/ 章节《第一章 数据表示》",
                      llm=fake)
    assert "计算机组成原理" in seen["text"]
    assert "第一章 数据表示" in seen["text"]


def test_code_generation_rejects_duplicate_hidden_tests():
    import pytest

    from deck.edu.agents import generate_code_question

    payload = ('{"title":"t","stem":"s","starter_code":"x",'
               '"sample_tests":[{"input":"1","expected":"1"}],'
               '"hidden_tests":[{"input":"1","expected":"1"}],'
               '"reference_solution":"print(1)","explanation":"","kp_tags":[]}')
    with pytest.raises(RuntimeError):
        generate_code_question("x", llm=lambda *a, **k: payload)
