# CodeMentor（码上学）· 计算机专业学习 Agent

> 参赛作品：**第十一届华为 ICT 大赛（2026-2027）· 创新赛 · 赛题 1「基于华为云产品打造 AI 创新应用」**
> 基线：fork 自 [`ggxj-php/Agent-Deck`](https://github.com/ggxj-php/Agent-Deck) @ `e4eb47d`（MIT）
> 状态：方案定稿、开发中（Day 0/12）——当前仓库 = 基线代码 + 设计与架构文档，教育域功能按计划开发。

面向计算机专业核心课程的「**可解释 AI 学习助教**」。不是聊天机器人：读讲义、跑学生代码、画图讲解、诊断错因、更新掌握度、给教师出班级看板，每一步都留证据。

## 12 天 MVP 范围

| 维度 | 内容 |
|---|---|
| 课程 | 《数据结构与算法》· 第 3 章「树与二叉树」 |
| 题库 | 20 题：8 选择 + 4 填空 + 6 编程 + 2 综合 |
| 工具 | 知识库检索 `search_knowledge`、代码判题 `judge_code`、画图 `draw_diagram` |
| Agent | Tutor（苏格拉底式讲解）/ Grader（判题 + 错因）/ Planner（掌握度 + 路径） |
| 页面 | 课程首页、练习工作台、教师看板（复用登录与会话） |
| 评测 | 20 题：普通模型直答 vs 本作品，含代码通过率 |

## 华为云架构（关键路径，不是「部署在 ECS 上」）

![CodeMentor 华为云架构](docs/design/architecture.png)

| 产品 | 作用 |
|---|---|
| **ModelArts Studio**（西南-贵阳一） | Tutor / Grader / Planner 推理，`bge-m3` 向量化 |
| **GaussDB** | 课程 / 题库 / 隐藏测试 / 学习事件 / 掌握度，教师看板聚合 |
| **OBS** | 讲义、隐藏测试、画图产物、评测报告、SQLite 备份 |
| **FunctionGraph** | 学生代码判题（无公网 VPC、限时限额） |
| **LTS / APM / IAM + DEW / CES** | 日志、链路、凭据、告警 |

## 文档

| 文档 | 内容 |
|---|---|
| [项目报告（申请表用）](docs/apply/2026-11-19-CodeMentor-项目报告.md) · [Word 版](docs/apply/CodeMentor-项目报告.docx) | 项目背景、选题方向、功能、技术方案、创新点、团队与进度、表单速填 |
| [技术方案](docs/design/2026-11-18-codementor-design.md) | 技术选型、华为云架构、12 天拆解、MVP 页面/接口清单、20 题评测 |
| [资源清单](docs/design/env-inventory.md) | 比赛环境资源与隔离检查（不写 IP/账号/密钥） |
| [复现说明](docs/design/reproduce.md) | 新环境 30 分钟跑起来 |
| [架构图脚本](docs/design/render_arch.py) | 改文案后重新生成 PNG |

## 快速开始（本地开发）

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # 填模型 key（任何 OpenAI 兼容服务）；不要提交
python -m deck.web            # http://127.0.0.1:8000
```

比赛环境（ModelArts Studio / GaussDB / OBS / FunctionGraph）见 [复现说明](docs/design/reproduce.md)。

## 目录结构

```
deck/                # 基线应用（FastAPI + SSE + 工具循环 + 知识库 + 画图 + 后台）
deck/edu/            # 教育域（新增，开发中）：API / 仓储 / 三角色 / 判题 / 掌握度
deck/tools/          # 工具注册表（新增 judge_code、edu 工具组）
docs/design/         # 本作品的设计文档与架构图
tests/               # pytest
scripts/             # 课程 seed、20 题评测、华为云连通性、密钥扫描（开发中）
```

## 测试与 CI

```bash
pytest -q
ruff check .
```

GitHub Actions 在 `main` 上运行：`ruff`、Python 3.11 / 3.12 测试、Docker 构建。

## 安全与合规

- 比赛使用**独立华为云环境**，不复用任何现有生产服务器、域名、账号、API Key；
- 仓库**不含**任何 key / token / 服务器信息；`.env`、`admin.json` 均被 `.gitignore` 忽略；
- 演示学生数据全部假名；讲义与题库自写；判题函数无公网、限时限额；
- 文档与比赛材料中只出现占位符（如 `<MAAS_API_KEY>`）。

## 许可与上游

- 基线 [Agent-Deck](https://github.com/ggxj-php/Agent-Deck)（MIT）；本仓库保留其 [LICENSE](LICENSE)，新增代码同样以 MIT 发布。
- 基线原有能力（登录/多会话/SSE 流式/工具调用/知识库/画图/后台管理）见上游 README；本仓库只在其上增加教育域与华为云接入。
