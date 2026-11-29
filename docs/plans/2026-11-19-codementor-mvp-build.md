> **历史设计文档 / 计划稿。** 当前已实现的功能、角色、接口与部署说明以仓库根 `README.md` 和 `docs/ADMIN.md`、`docs/CUSTOMIZE.md` 为准；本文保留当时的设计取舍。

# CodeMentor MVP 实施计划（本地可跑 → 云端接入）

> 依据：[技术方案](../design/2026-11-18-codementor-design.md)（已确认）
> 范围：12 天 MVP 中的**本地可开发部分**；华为云资源（MaaS/GaussDB/OBS/FunctionGraph）先用适配层 + 本地回退，拿到账号后切配置。
> 约束：只改新建的 `codementor` 仓库；不碰其他仓库；仓库零密钥；基线测试保持通过。

**Goal**：在不依赖华为云账号的前提下，把教育域（课程/20 题/判题/三角色/看板）做成本地可跑、可测试、可演示的完整闭环；云适配层留好开关。

**Architecture**：`deck/edu/` 新包承载教育域（SQLite 开发库，GaussDB 适配预留）；判题先本地受限 subprocess，FunctionGraph 客户端按接口实现；前端 3 个原生页面复用 `/api/chat` 的 SSE 管线；教师看板走 SQL 聚合。

**Tech Stack**：Python 3.12 / FastAPI / SQLite（开发）/ pytest / 原生 HTML+JS；生产：ModelArts Studio、GaussDB、OBS、FunctionGraph。

## Global Constraints

- 基线 `e4eb47d` 的 192 个测试必须继续通过；新增测试独立文件。
- 所有密钥/服务器信息只用环境变量与占位符；不新增会入库的配置。
- 判题只接受 `exercise_id + 代码字符串`，不接收路径/URL；隐藏用例不出现在 API 响应与日志。
- 学生数据全部假名；教师接口只对 `is_admin=1` 开放。
- 中文 UI；手机屏幕可用（不引入前端构建链）。

## Review Focus（最容易翻车的输入）

1. 学生代码死循环 / 调 `sys.exit` / 读环境变量 → 必须超时返回 error，不拖垮服务。
2. 空题库、未选课、重复提交 → 页面显示空态/幂等，不 500。
3. MaaS 超时/401 → 判题与看板不受影响，Tutor 明确降级提示。
4. 非教师访问 `/api/edu/teacher/*` 或篡改 `class_id` → 403/404，不泄露别班数据。
5. 隐藏测试（expected）泄露到前端响应、日志、错误信息 → 只返回通过/失败与脱敏摘要。

---

## 任务

### T1 环境与基线验证

- Files：`.venv`（忽略）、不改代码
- Steps：`python -m venv .venv && pip install -r requirements.txt -r requirements-dev.txt`；`pytest -q` 基线全绿；`ruff check .` 全绿。
- 验收：pytest 0 failed；ruff 0 error。

### T2 课程内容与题库

- Files：`knowledge/ds-tree/lecture.md`、`deck/edu/content.py`（纯数据，`COURSE`/`CHAPTER`/`EXERCISES`）
- 验收：20 题（8 choice/4 fill/6 code/2 analysis）、id 连续、每个 `source_ref` 锚点存在；6 道 code 参考解通过全部 hidden tests。

### T3 教育域存储

- Files：`deck/edu/config.py`、`deck/edu/schema.py`、`deck/edu/store.py`、`tests/test_edu_store.py`
- Interfaces：`EduStore(path)`；`init()`；`upsert_content(COURSE, CHAPTER, EXERCISES)`；`list_courses(user_id)`；`outline(course_id, user_id)`；`get_exercise(eid)`；`get_tests(eid)`；`create_attempt(...) -> id`；`get_attempt(aid)`；`list_attempts(user_id)`；`upsert_mastery(user_id, kp, score, attempts)`；`get_mastery(user_id)`；`class_overview(cid)`；`class_heatmap(cid)`；`class_students(cid)`。
- 验收：临时库 CRUD 测试通过；尝试唯一 id；掌握度 upsert 幂等。

### T4 判题与掌握度

- Files：`deck/edu/judge.py`、`deck/edu/mastery.py`、`tests/test_edu_judge.py`、`tests/test_edu_mastery.py`
- Interfaces：`judge_code(exercise_id, code, tests, backend="local") -> JudgeResult`；`apply_attempt(store, user_id, exercise, verdict, hint_level, duration_ms)`。
- 验收：正确代码 pass；错误代码 fail 且带失败用例摘要；死循环 2s 超时返回 error；语法错误 error；掌握度按 EWMA 变化且 clamp 0~1。

### T5 三角色 Agent

- Files：`deck/edu/agents.py`、`deck/edu/prompts/*.md`、`tests/test_edu_agents.py`
- Interfaces：`build_system_prompt(role, exercise=None, hints=None) -> str`；`diagnose(exercise, attempt, result, llm=None) -> dict`；`make_plan(mastery, attempts, exercises, llm=None) -> dict`；`ERROR_CLASSES`。
- 验收：LLM 返回非法 JSON 时回退规则结果；diagnose 的 error_class 必在 6 类内；plan 推荐题号必须存在于题库；Tutor 提示词不含表情包要求。

### T6 教育域 API

- Files：`deck/edu/api.py`、`deck/web/app.py`（include_router + 静态页路由）、`tests/test_edu_api.py`
- Endpoints：见设计文档 §9.2（1-18）；教师接口校验 `is_admin`；错误统一 `{"ok":false,"error":{...}}`。
- 验收：TestClient 覆盖课程/题面/提交/看板/越权 403；隐藏用例不出现在响应。

### T7 Tutor 接入 `/api/chat`

- Files：`deck/core.py`（`DeckAgent(system_prompt=...)`）、`deck/web/app.py`（ChatRequest 增加 `edu_role`/`edu_context`）
- 验收：带 `edu_role=tutor` 时 system prompt 含题面与苏格拉底规则；不带时行为与基线一致；基线测试不破。

### T8 前端三页

- Files：`deck/web/static/{study.html,practice.html,teacher.html,edu.css,edu.js,practice.js,teacher.js}`
- 验收：登录后可访问 `/study`、`/study/practice/{id}`、`/teacher`；练习页提交→判题→提示→画图闭环；错误提示可读。

### T9 演示数据与种子

- Files：`scripts/seed_course.py`
- 验收：一条命令生成课程/20 题/1 班/8 名假学生/约 160 条提交；看板有数据；重复执行幂等。

### T10 云适配层与健康检查

- Files：`deck/edu/cloud.py`（FunctionGraph/OBS 客户端封装，未配置时明确降级）、`scripts/smoke_huawei.py`
- 验收：未配置时 `/api/edu/health` 返回各依赖 `not_configured`，不报错；配置后返回 `ok`。

### T11 评测脚本

- Files：`scripts/eval_20.py`、`scripts/make_report.py`
- 验收：无 MaaS key 时 `--dry-run` 产出结构正确的占位报告；有 key 时跑 baseline/system 两组。

### T12 收尾验证

- 验收：`pytest -q` 全绿；`ruff check .` 全绿；本地起 `python -m deck.web` 用 curl 走通登录→课程→提交→看板；README 状态更新；推送到 `codementor`（GitHub + Gitee 镜像）并 CI 绿。

---

## 执行顺序

T1 → T2 → T3 → T4 → T5 → T6 → T7 → T8 → T9 → T10 → T11 → T12

> T2 由子代理产出内容，主代理同时做 T3；T3/T4 完成后才接 T6。
