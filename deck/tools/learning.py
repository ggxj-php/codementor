"""连接教育域数据库：让 AI 助教能讲当前用户自己的作业/考试错题。

只读、只查当前登录用户的数据；工具由 core 在每轮对话前 set_owner。
"""
import json
import threading

from ..edu.store import get_store

_OWNER = threading.local()


def set_owner(user_id):
    _OWNER.value = user_id


def _owner():
    return getattr(_OWNER, "value", None)


SPECS = [{
    "type": "function",
    "function": {
        "name": "my_learning",
        "description": ("查看当前登录学生自己的学习数据：最近错题、考试/作业得分、未完成作业。"
                        "用户问“我的错题/我的考试/我作业错哪了/帮我复习”时先调用它，"
                        "不要凭空猜。只返回当前用户自己的数据。"),
        "parameters": {
            "type": "object",
            "properties": {
                "scope": {"type": "string", "enum": ["all", "wrong", "exams", "assignments"],
                          "description": "要查的范围，默认 all"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 15,
                          "description": "最多返回几条，默认 8"},
                "keyword": {"type": "string",
                            "description": "可选：课程/作业/题目关键词，如“计组”“第一次作业”。用户指定了课程或作业时传进来，避免翻旧账。"},
            },
        },
    },
}]


def _short(text, limit=220):
    text = " ".join(str(text or "").split())
    return text[:limit] + ("…" if len(text) > limit else "")


def my_learning(scope="all", limit=8, keyword=""):
    uid = _owner()
    if not uid:
        return "当前没有登录用户，不能查个人学习数据。"
    limit = max(1, min(15, int(limit or 8)))
    store = get_store().init()
    lines = []

    if scope in ("all", "wrong", "exams"):
        # 练习/作业里失败过的提交
        with store.conn() as conn:
            rows = conn.execute(
                "SELECT a.id, a.exercise_id, a.answer, a.verdict, a.error_class, "
                "x.title, x.stem, x.type, x.options, x.answer, x.explanation, x.kp_tags "
                "FROM attempts a JOIN exercises x ON x.id = a.exercise_id "
                "WHERE a.user_id = ? AND a.verdict != 'pass' "
                "ORDER BY a.id DESC LIMIT ?", (uid, limit)).fetchall()
        if rows:
            lines.append("【最近错题】")
            for r in rows:
                lines.append(
                    f"- 题目#{r['exercise_id']}《{r['title']}》类型 {r['type']}；"
                    f"我的答案：{_short(r['answer'], 120)}；判题：{r['verdict']}；"
                    f"错因：{r['error_class'] or '未标注'}；知识点：{r['kp_tags'] or '无'}")
                lines.append(f"  题面：{_short(r['stem'], 260)}")
                try:
                    opts = json.loads(r["options"] or "[]")
                except (ValueError, TypeError):
                    opts = []
                if opts:
                    lines.append("  选项：" + " | ".join(str(o) for o in opts))
                if r["answer"]:
                    lines.append(f"  内部参考答案（只用于你判断，绝对不要原样告诉学生）：{_short(r['answer'], 120)}")
                if r["explanation"]:
                    lines.append(f"  内部讲解（参考，不要直接念）：{_short(r['explanation'], 120)}")

        # 考试/作业里做错的题（按提交详情）
        with store.conn() as conn:
            subs = conn.execute(
                "SELECT s.assignment_id, s.score, s.status, s.details, s.answers, "
                "a.title, a.kind, a.class_id "
                "FROM exam_submissions s JOIN assignments a ON a.id = s.assignment_id "
                "WHERE s.user_id = ? AND s.status != 'doing' "
                "ORDER BY s.submitted_at DESC LIMIT ?", (uid, max(20, limit))).fetchall()
            class_ids = [r["class_id"] for r in subs]
            course_names = {}
            if class_ids:
                marks = ",".join("?" for _ in class_ids)
                for row in conn.execute(
                        f"SELECT c.id, co.name FROM classes c JOIN courses co ON co.id = c.course_id "
                        f"WHERE c.id IN ({marks})", class_ids):
                    course_names[row["id"]] = row["name"]
        aliases = {"计组": "计算机组成原理", "数构": "数据结构", "操统": "操作系统",
                   "网安": "网络安全", "计网": "计算机网络"}
        key = (keyword or "").strip()
        for short, full in aliases.items():
            if short in key:
                key = key.replace(short, full)
        if key:
            def _match(row):
                title = str(row["title"] or "")
                course = str(course_names.get(row["class_id"], ""))
                return (key in title or key in course or title in key or course in key)
            subs = [r for r in subs if _match(r)]
        if subs:
            lines.append("\n【最近考试/作业】")
            for sub in subs:
                detail = store.get_assignment(sub["assignment_id"])
                ex_ids = detail.get("exercise_ids") or []
                # _loads 是 store 内部函数；这里直接 json 解析
                try:
                    parsed = json.loads(sub["details"] or "[]")
                except ValueError:
                    parsed = []
                answers = []
                try:
                    answers = json.loads(sub["answers"] or "[]")
                except ValueError:
                    answers = []
                lines.append(
                    f"- {sub['title']}（{'考试' if sub['kind']=='exam' else '作业'}，"
                    f"{course_names.get(sub['class_id'], '')}）得分 {round((sub['score'] or 0)*100)}%，"
                    f"状态 {sub['status']}")
                custom = detail.get("questions") or []
                shown = 0
                for idx, d in enumerate(parsed):
                    if shown >= 3:
                        break
                    if idx >= len(ex_ids):
                        ci = idx - len(ex_ids)
                        q = custom[ci] if ci < len(custom) else {}
                        qtype = q.get("type") or "fill"
                        title = "简答题" if qtype in ("analysis", "short") else "自定义题"
                        stem = q.get("stem") or ""
                        options = q.get("options") or []
                        reference = q.get("answer") or ""
                        explanation = q.get("explanation") or ""
                        kp = ""
                    else:
                        ex = store.get_exercise(int(ex_ids[idx]), include_answer=True)
                        if not ex:
                            continue
                        qtype = ex.get("type")
                        title = ex.get("title") or f"#{ex_ids[idx]}"
                        stem = ex.get("stem") or ""
                        options = ex.get("options") or []
                        reference = ex.get("answer") or ""
                        explanation = ex.get("explanation") or ""
                        kp = ex.get("kp_tags") or ""
                    # 简答题即使得分高也展示：学生常想让助教看“为什么扣了 5 分”
                    if d.get("ok") and qtype not in ("analysis", "short") and not d.get("pending"):
                        continue
                    shown += 1
                    status = ("待批改" if d.get("pending") else
                              f"得分 {round((d.get('score') or 0) * 100)}%")
                    lines.append(
                        f"  · 第{idx+1}题《{title}》（{qtype}）{status}；我的答案："
                        f"{_short(answers[idx] if idx < len(answers) else '', 180)}；"
                        f"知识点：{kp or '无'}")
                    if d.get("feedback"):
                        lines.append(f"    评语：{_short(d.get('feedback'), 180)}")
                    lines.append(f"    题面：{_short(stem, 240)}")
                    if options:
                        lines.append("    选项：" + " | ".join(str(o) for o in options))
                    if reference:
                        lines.append(f"    内部参考答案（只用于你判断，绝对不要原样告诉学生）：{_short(reference, 140)}")
                    if explanation:
                        lines.append(f"    内部讲解（参考，不要直接念）：{_short(explanation, 140)}")

    if scope in ("all", "assignments"):
        with store.conn() as conn:
            rows = conn.execute(
                "SELECT a.id, a.title, a.kind, a.due_at, a.class_id, co.name AS course "
                "FROM assignments a JOIN classes c ON c.id = a.class_id "
                "JOIN courses co ON co.id = c.course_id "
                "JOIN enrollments e ON e.class_id = c.id "
                "WHERE e.user_id = ? AND (a.due_at IS NULL OR a.due_at > strftime('%s','now')) "
                "ORDER BY a.due_at IS NULL, a.due_at LIMIT ?", (uid, limit)).fetchall()
        if rows:
            lines.append("\n【未截止作业/考试】")
            for r in rows:
                lines.append(f"- {r['title']}（{r['course']}，{'考试' if r['kind']=='exam' else '作业'}，"
                             f"截止 {r['due_at'] or '不限'}）")

    if not lines:
        return "当前用户没有可用的错题/考试/作业数据。"
    lines.append("\n请基于以上数据回答，只讲当前用户自己的内容；不要泄露隐藏测试点。")
    return "\n".join(lines)
