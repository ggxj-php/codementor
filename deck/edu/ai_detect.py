"""代码 AI 可疑率：基于代码风格/结构/行为信号的启发式评分。

注意：这不是"判定 AI 代写"，只是给教师一个复核优先级。单独一份提交无法证明来源，
需要结合过程性证据（编辑历史、粘贴、口头答辩等）。
"""
import json
import re
from pathlib import Path

LEVELS = ((55, "high"), (35, "medium"), (0, "low"))


def _ratio(n: int, d: int) -> float:
    return n / d if d else 0.0


def score_code(code: str, elapsed_seconds: float | None = None,
               run_count: int | None = None) -> dict:
    code = (code or "").replace("\r\n", "\n")
    lines = [line for line in code.split("\n") if line.strip()]
    if len(code.strip()) < 30:
        return {"score": 0, "level": "low", "reasons": ["代码太短，样本不足"],
                "caveat": "启发式评分，仅供教师复核，不构成 AI 代写认定"}
    reasons = []
    score = 22

    # 1. 空格/格式规范度：AI 常输出 PEP8 风格
    spaced_ops = len(re.findall(r"\s[=+\-*/<>!]=?\s", code))
    tight_ops = len(re.findall(r"\w[=+\-*/<>!]=?\w", code))
    spacing_ratio = _ratio(spaced_ops, spaced_ops + tight_ops)
    if spacing_ratio >= 0.75:
        score += 18
        reasons.append(f"运算符空格规范（{spacing_ratio:.0%}），风格接近自动生成")
    elif spacing_ratio <= 0.35:
        score -= 8
        reasons.append("运算符空格较少，更像手写习惯")

    # 2. 注释/文档字符串
    has_docstring = bool(re.search(r'^\s*(?:"""|\'\'\')', code, re.M))
    comment_lines = len(re.findall(r"^\s*#", code, re.M))
    if has_docstring:
        score += 8
        reasons.append("带函数/模块 docstring")
    # 解释算法步骤的注释是 AI 题解很典型的特征；手写草稿一般很少写
    explanatory = bool(re.search(r"#.*(排序|遍历|交换|循环|递归|判断|二分|栈|队列|哈希|动态规划|边界|输入)", code))
    if explanatory:
        score += 10
        reasons.append("有解释算法步骤的注释，像题解式代码")
    if comment_lines >= 2 and len(lines) > 8:
        score += 8
        reasons.append("多行解释性注释，像题解式代码")


    # 3. 命名风格
    names = re.findall(r"\b[a-zA-Z_][a-zA-Z0-9_]{2,}\b", code)
    long_names = [n for n in names if len(n) >= 6 and n not in {
        "return", "import", "append", "extend", "print", "input", "range",
        "while", "break", "continue", "sorted", "reverse", "format"}]
    snake = len(re.findall(r"\b[a-z]+_[a-z0-9_]+\b", code))
    if len(long_names) >= 3:
        score += 9
        reasons.append("多个描述性长命名，不像初学者随手命名")
    if snake >= 2:
        score += 4
        reasons.append("统一 snake_case 命名")
    single = len(re.findall(r"\b[a-zA-Z]\b", code))
    # AI 也常用 i/j/n/a 这种短变量，不能重罚；只有连注释都没有时才作为手写线索
    if single >= 6 and not explanatory:
        score -= 2
        reasons.append("单字母变量多且没有解释性注释，略像手写草稿")

    # 4. 类型注解 / main guard / 结构化
    if re.search(r"def\s+\w+\s*\([^)]*:\s*(int|str|list|dict|float|bool)", code):
        score += 8
        reasons.append("使用类型注解")
    if re.search(r'if\s+__name__\s*==\s*["\']__main__["\']', code):
        score += 5
        reasons.append("带 if __name__ == '__main__' 入口")
    if re.search(r"^\s*def\s+\w+", code, re.M) and len(lines) >= 12:
        score += 5
        reasons.append("拆成函数/结构化写法")

    # 5. 较成熟的写法
    advanced = 0
    for pattern, label in (
        (r"sys\.stdin\.read", "整体读取 stdin"),
        (r"collections\.(deque|defaultdict|Counter)", "使用 collections 数据结构"),
        (r"heapq\.", "使用 heapq"),
        (r"\[[^\]\n]+for\s+\w+\s+in\s+[^\]]+\]", "列表推导式"),
        (r"enumerate\(", "使用 enumerate"),
        (r"try\s*:", "try/except 容错"),
        (r"f[\"']", "f-string"),
    ):
        if re.search(pattern, code):
            advanced += 1
            reasons.append("出现成熟写法：" + label)
    score += min(14, advanced * 4)

    # 6. 边界处理
    if re.search(r"(if\s+not\s+\w+|len\([^)]*\)\s*==\s*0|is\s+None|==\s*0\b)", code):
        score += 4
        reasons.append("主动处理空输入/边界")

    # 6.5 完整可交题：读入 + 输出 + 无调试残留
    has_input = bool(re.search(r"\b(input\(|sys\.stdin)", code))
    has_output = bool(re.search(r"\bprint\(|sys\.stdout", code))
    has_debug = bool(re.search(r"print\(\s*[\"'](debug|test|xx|ddd)", code, re.I))
    if has_input and has_output and not has_debug:
        score += 7
        reasons.append("完整实现读入/输出，像可直接提交的题解")
    if len(lines) >= 10:
        score += 3
        reasons.append("代码结构完整")
    if explanatory and re.search(r"(for\s+.*range|while\s+.*<|\bswap\b|冒泡|快速排序|二分)", code):
        score += 5
        reasons.append("标准算法题解结构 + 解释性注释")

    # 7. 手写痕迹
    if re.search(r"(TODO|FIXME|XXX|print\(\s*[\"']debug)", code, re.I):
        score -= 10
        reasons.append("有 TODO/调试输出等草稿痕迹")
    if re.search(r"(不要|这里|感觉|先这样|临时|应该)", code):
        score -= 6
        reasons.append("代码里带口语化备注")
    if len(re.findall(r"\n\s*\n\s*\n", code)) > 1:
        score -= 3
        reasons.append("空行较多，排版不太统一")

    # 8. 行为信号：做得太快太完整
    if elapsed_seconds and elapsed_seconds > 0:
        chars_per_min = len(code) / max(1.0, elapsed_seconds / 60)
        if elapsed_seconds < 180 and len(code) > 350:
            score += 12
            reasons.append(f"用时很短（{int(elapsed_seconds)} 秒）却写了 {len(code)} 字符")
        elif chars_per_min > 120:
            score += 5
            reasons.append("单位时间产出偏高")
    if run_count is not None and run_count <= 1 and spacing_ratio > 0.75 and len(code) > 300:
        score += 5
        reasons.append("几乎没试错就一次写完整")

    score = max(0, min(100, round(score)))
    level = next(name for threshold, name in LEVELS if score >= threshold)
    return {"score": score, "level": level, "reasons": reasons[:8],
            "caveat": "启发式评分，仅供教师复核，不构成 AI 代写认定"}


_SKILL_PATH = Path(__file__).resolve().parent / "skills" / "ai_code_detection.md"
_SKILL_CACHE = ""


def _skill_prompt() -> str:
    global _SKILL_CACHE
    if not _SKILL_CACHE:
        try:
            _SKILL_CACHE = _SKILL_PATH.read_text(encoding="utf-8")
        except OSError:
            _SKILL_CACHE = "评估学生代码的 AI 代写可疑率，输出 JSON：score/confidence/reasons。"
    return _SKILL_CACHE


def _json_object(text: str) -> dict:
    text = re.sub(r"<\s*/?\s*(tool_[a-zA-Z_]+|tool_call|tool_result)[^>]*>", "", text or "")
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return {}
    try:
        data = json.loads(text[start:end + 1])
        return data if isinstance(data, dict) else {}
    except Exception:                                # noqa: BLE001
        return {}


def score_code_llm(code: str, exercise: dict | None = None,
                   heuristic: dict | None = None, llm=None,
                   threshold: int = 25) -> dict:
    """规则 + AI 综合评分。规则分过低的不调用模型，省时省钱。"""
    base = heuristic or score_code(code)
    code = (code or "").replace("\r\n", "\n")
    if len(code.strip()) < 40 or base["score"] < threshold:
        base["method"] = "rules"
        base["ai_used"] = False
        return base

    title = str((exercise or {}).get("title") or "")
    stem = str((exercise or {}).get("stem") or "")[:1200]
    prompt = (
        _skill_prompt()
        + f"\n\n【题目】{title}\n{stem}\n"
        + f"\n【规则预筛】{base['score']} 分；信号：{'；'.join(base['reasons'][:5])}\n"
        + f"\n【学生代码（{len(code)} 字符）】\n```python\n{code[:3000]}\n```\n"
        + "\n只输出 JSON，不要解释。"
    )
    raw = ""
    try:
        if llm is None:
            from ..llm import complete

            raw = complete([{"role": "user", "content": prompt}], max_tokens=1200,
                           thinking=False, timeout=45)
        else:
            raw = llm([{"role": "user", "content": prompt}], max_tokens=1200,
                      thinking=False, timeout=45)
    except Exception:                                # noqa: BLE001
        raw = ""
    data = _json_object(raw)
    if not data or "score" not in data:
        base["method"] = "rules"
        base["ai_used"] = False
        base["reasons"] = base["reasons"] + ["AI 复核不可用，已回退规则分"]
        return base
    try:
        ai_score = max(0, min(100, float(data.get("score"))))
    except (TypeError, ValueError):
        ai_score = float(base["score"])
    try:
        confidence = max(0.0, min(1.0, float(data.get("confidence") or 0.5)))
    except (TypeError, ValueError):
        confidence = 0.5
    weighted = base["score"] * 0.45 + ai_score * 0.55
    # 规则分作为下限：AI 有时会把“短但完整”的题解误判成手写
    final = round(max(weighted, base["score"]))
    reasons = [str(x) for x in (data.get("reasons") or []) if str(x).strip()][:5]
    if not reasons:
        reasons = base["reasons"][:4]
    level = next(name for threshold_, name in LEVELS if final >= threshold_)
    return {
        "score": final, "level": level, "confidence": round(confidence, 2),
        "ai_score": round(ai_score, 1), "rule_score": base["score"],
        "reasons": reasons, "rule_reasons": base["reasons"][:4],
        "method": "rules+ai", "ai_used": True,
        "caveat": "AI 辅助可疑率，仅供教师复核，不构成 AI 代写认定",
    }
