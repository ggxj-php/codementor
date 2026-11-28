"""本地判题沙箱测试。"""
from deck.edu.judge import LocalJudge, judge_code

ECHO = "import sys\nprint(' '.join(sys.stdin.read().split()))\n"


def test_pass_all_cases():
    result = judge_code(13, ECHO, [
        {"input": "1 2 3", "expected": "1 2 3"},
        {"input": "", "expected": ""},
    ])
    assert result.verdict == "pass"
    assert result.passed == result.total == 2
    assert result.backend == "local"


def test_wrong_output_fails():
    result = LocalJudge().run("print('no')", [{"input": "", "expected": "yes"}])
    assert result.verdict == "fail"
    assert result.failed_cases[0]["reason"] == "输出不一致"


def test_timeout_is_error():
    result = LocalJudge(time_limit_ms=300).run("while True:\n    pass", [{"input": "", "expected": ""}])
    assert result.verdict == "error"
    assert "超时" in result.failed_cases[0]["reason"] or result.stderr


def test_syntax_error_is_error():
    result = LocalJudge().run("def broken(:\n    pass", [{"input": "", "expected": ""}])
    assert result.verdict == "error"
    assert result.stderr


def test_too_much_code_rejected():
    result = LocalJudge().run("x = 1\n" * 5000, [{"input": "", "expected": ""}])
    assert result.verdict == "error"
    assert "太长" in result.error
