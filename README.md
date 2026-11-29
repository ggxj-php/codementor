# 码上学 CodeMentor · 计算机专业 AI 学习 Agent

> **第十一届华为 ICT 大赛（2026-2027）· 创新赛 · 赛题 1「基于华为云产品打造 AI 创新应用」**  
> 基线：[`ggxj-php/Agent-Deck`](https://github.com/ggxj-php/Agent-Deck)（MIT）  
> 本仓库：教育域 MVP + 教师后台 + 华为云判题/存储接入

[![CI](https://github.com/ggxj-php/codementor/actions/workflows/ci.yml/badge.svg)](https://github.com/ggxj-php/codementor/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688)](https://fastapi.tiangolo.com/)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

码上学是一个面向高校计算机专业课程的 **AI 学习助教 + 班级教学平台**。  
它不是只会聊天的机器人：能读讲义、看学生自己的作业/考试记录、跑代码、讲错题、生成题目、批改答卷，并把学习过程沉淀成教师可用的学情数据。

## 界面预览

| 学生首页 | 练习页（LaTeX 公式） |
|---|---|
| ![学生首页](docs/images/home.png) | ![练习页](docs/images/practice.png) |

| AI 助教 | 教师后台 |
|---|---|
| ![AI 助教](docs/images/assistant.png) | ![教师后台](docs/images/teacher-admin.png) |

---

## 1. 项目解决什么问题

计算机基础课（数据结构、计算机组成原理等）普遍存在三个问题：

- **学生自习缺反馈**：看答案看不懂，问 AI 又容易直接得到答案，缺少“先想再提示”的过程。
- **教师缺过程数据**：作业和考试只有分数，看不到某道题、某个知识点到底卡在哪。
- **AI 使用缺少边界**：AI 生成作业、考试作弊难发现，隐藏测试点容易泄露。

码上学把「AI 助教」「课程/题库」「作业/考试」「教师学情」放在同一套系统里，并让华为云承担关键路径上的模型推理、代码判题和对象存储。

---

## 2. 功能总览

### 2.1 学生端

| 模块 | 能力 |
|---|---|
| 首页工作台 | 课程进度、今日计划、继续学习、错题本、课程排行 |
| 学习中心 | 先选课程 → 章节/知识点 → 原题练习；课程进度按考试/作业合并计算 |
| 练习页 | 单选/多选/填空/简答/编程；LaTeX 公式；样例测试；代码调试运行 |
| 考试/作业 | 开始页、限时倒计时、自动保存草稿、截止/切屏/粘贴等强制交卷 |
| 成绩与答卷 | 客观题即时判分；编程题测试点判题；简答题 AI/教师评分；AI 可疑率提示 |
| 错题本 | 练习错题 + 考试/作业错题统一进入；按来源标记，可直接重做 |
| AI 助教 | 苏格拉底式讲题、引用讲义、查看**本人**的错题/考试/作业后针对性讲解 |

### 2.2 教师端

| 模块 | 能力 |
|---|---|
| 课程管理 | 创建课程、生成课程码、管理章节/题库；教师只能管理自己的课程 |
| 题库 | 单选、多选、填空、简答、编程题；知识点标签；可见性控制 |
| AI 出题 | 按题型批量生成；难度按可编辑比例分配；参考解先过样例/沙箱 |
| 编程题 | 样例测试 + 隐藏测试点；学生只能看样例，教师可看全部测试点 |
| 作业/考试 | 组卷、限时、截止时间、防粘贴、切屏次数、自动交卷 |
| 批改 | 客观题自动判分；编程题 FunctionGraph/本地判题；简答题 AI 评分 + 教师复核 |
| 学情 | 班级概览、学生成绩、知识点热力图、错题排行、AI 代写可疑率 |
| 用户审批 | 教师注册需管理员审批；教师不能看其他教师课程 |

### 2.3 管理员端

- 全局课程/题库/用户管理
- 教师注册审批/拒绝
- 华为云服务状态（MaaS、FunctionGraph、OBS、LTS）
- 模型配置、工具组开关、系统提示词、技能包管理
- 运行概览、访问统计、风险扫描

---

## 3. AI 助教是怎么工作的

AI 助教不是把整份数据库塞进提示词，而是通过**工具调用**按需取数据：

```text
学生提问
  └─ DeckAgent（SSE 流式）
       ├─ search_knowledge     检索课程讲义，回答时带“出处”
       ├─ my_learning          查当前用户自己的错题/考试/作业/待办
       ├─ judge_code           跑代码，看样例与测试点
       ├─ draw_diagram         画树、流程图、结构图
       └─ 其他通用工具          文件、文档、计算、浏览器等（可在后台按组开关）
```

### 3.1 `my_learning`：个人学习数据

- 只读、只查当前登录用户
- 练习错题：题目、选项、学生答案、判题结果、错因
- 考试/作业：得分、逐题对错、简答题答卷（即使高分也返回）
- 未截止作业/考试
- 支持关键词：`计组` → `计算机组成原理`、`数构` → `数据结构` 等
- 会返回**内部参考答案/讲解**，但提示词明确要求助教只用于判断和设计提示，**不直接告诉学生答案**

### 3.2 防作弊与 AI 可疑率

- 考试可配置：禁止粘贴、切屏提醒/次数上限、超时强制交卷
- 编程题判题记录运行时间、粘贴行为、切屏次数
- 可疑率 = 规则特征 + LLM 复核；只作为教师复核线索，不构成认定
- 简答题支持 AI 评分，教师可复核/改分

---

## 4. 华为云接入（关键路径）

| 华为云产品 | 在项目中的用途 | 代码位置 |
|---|---|---|
| **MaaS / ModelArts Studio** | OpenAI 兼容接口提供对话、出题、简答评分、AI 可疑率复核 | `deck/llm.py`、`deck/edu/agents.py` |
| **FunctionGraph** | 学生代码判题：无公网、限时限额，返回逐测试点结果 | `deck/edu/cloud.py`、`scripts/functiongraph_judge/` |
| **OBS** | 讲义、生成物、评测报告/备份同步 | `deck/edu/cloud.py`、`scripts/obs_sync.py` |
| **LTS** | 应用日志 / HTTP 访问日志异步上报；后台健康检查 | `deck/edu/lts_log.py`、`deck/edu/cloud.py` |
| **ECS** | 部署 FastAPI + Nginx + SQLite/应用运行环境 | `Dockerfile`、`docker-compose.yml` |

> 本地开发可以不装华为云 SDK：判题自动回退到受限子进程，存储回退本地文件。  
> 比赛环境通过环境变量启用 FunctionGraph / OBS / LTS，不在仓库保存任何 AK/SK。

### 架构

```text
浏览器 / 手机 WebView
        │ HTTPS
        ▼
   Nginx（同机反代）
        │
        ▼
 FastAPI（SSE + 静态页面 + 教育域 API）
   ├── SQLite（deck 聊天库 / deck/edu 教育库）
   ├── MaaS OpenAI 兼容接口 ── 对话 / 出题 / 评分 / 可疑率
   ├── FunctionGraph ───────── 学生代码判题（隐藏测试点）
   ├── OBS ─────────────────── 附件 / 产物 / 报告
   └── LTS ─────────────────── 日志与健康检查
```

---

## 5. 技术栈

- **后端**：Python 3.10+、FastAPI、Uvicorn、SQLite
- **前端**：原生 HTML/CSS/JavaScript、SSE 流式、MathJax（LaTeX）、Playwright 冒烟测试
- **AI**：OpenAI 兼容 Chat Completions；工具调用循环；可配置 thinking / max_tokens / 超时
- **判题**：本地子进程 rlimit（开发）/ 华为云 FunctionGraph（比赛）
- **部署**：Docker / docker-compose / systemd + Nginx
- **测试**：pytest、ruff、GitHub Actions（3.11/3.12 + Docker build）

---

## 6. 快速开始（本地）

### 6.1 安装

```bash
git clone https://github.com/ggxj-php/codementor.git
cd codementor

python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
# 比赛环境需要华为云 SDK 时再装：
# pip install -r requirements-cloud.txt
```

### 6.2 配置

```bash
cp .env.example .env
```

最少填写：

```dotenv
# 任意 OpenAI 兼容模型服务；比赛环境换成 MaaS 的地址与模型名
DEEPSEEK_API_KEY=<your-key>
DEEPSEEK_BASE_URL=https://api.modelarts-maas.com/openai/v1
DEEPSEEK_MODEL=<maas-model-name>

# 首次启动自动创建管理员，登录后请立刻改密码
TAFFY_ADMIN_NAME=admin
TAFFY_ADMIN_PASSWORD=<strong-password>
```

> `.env`、`admin.json`、`.cache/` 都已被 `.gitignore` 忽略；**不要把真实 Key 提交到仓库**。

### 6.3 启动

```bash
python -m deck.web
# http://127.0.0.1:8000/login
```

可选：初始化演示课程/题库：

```bash
python scripts/seed_course.py
```

### 6.4 华为云环境变量（可选）

```dotenv
# 判题：local（默认）或 functiongraph
EDU_JUDGE_BACKEND=functiongraph
EDU_JUDGE_FUNCTION_URN=<functiongraph-urn>

# LTS 日志（应用日志 + 访问日志；不配则只写本地）
LTS_LOG_GROUP_ID=<lts-log-group-id>
LTS_LOG_STREAM_ID=<lts-log-stream-id>
LTS_ENDPOINT=https://lts-access.cn-southwest-2.myhuaweicloud.com:8102

# 华为云凭据（比赛环境由 DEW/环境变量注入，不提交）
HUAWEI_AK=<ak>
HUAWEI_SK=<sk>
HUAWEI_PROJECT_ID=<project-id>
HUAWEI_REGION=cn-southwest-2

# OBS
EDU_OBS_BUCKET=<bucket>
EDU_OBS_ENDPOINT=https://obs.cn-southwest-2.myhuaweicloud.com

# 数据：默认 SQLite；比赛环境可切 GaussDB（预留）
EDU_DB_BACKEND=sqlite
```

FunctionGraph 判题函数部署：

```bash
python scripts/deploy_functiongraph.py
```

OBS 同步服务（可选）：

```bash
sudo cp deploy/codementor-obs-sync.service /etc/systemd/system/
sudo cp deploy/codementor-obs-sync.timer /etc/systemd/system/
sudo systemctl enable --now codementor-obs-sync.timer
```

---

## 7. 角色与演示流程

| 角色 | 进入方式 | 能做什么 |
|---|---|---|
| 学生 | 学生注册 / 登录 | 加入课程、做题、考试/作业、看成绩与错题、问 AI 助教 |
| 教师 | 教师注册 → 管理员审批 | 管理自己的课程/题库/作业/考试/学情 |
| 管理员 | 内置管理员账号 | 全局课程、题库、用户、教师审批、云服务；系统后台入口 `/admin/system` |

推荐演示顺序：

1. 管理员登录 → 审批一个教师账号
2. 教师登录 → 创建课程 → 建章节 → AI 批量出题 → 组一份考试
3. 学生登录 → 加入课程 → 做练习/考试 → 查看成绩与错题
4. 学生打开 AI 助教 → 问「我最近有哪些错题」「计组第一次作业第一题啥意思」
5. 教师查看学情、答卷、AI 可疑率、隐藏测试点

---

## 8. 目录结构

```text
deck/                     # 基线 Agent 应用（登录 / 多会话 / SSE / 工具 / 知识库 / 后台）
deck/edu/                 # 教育域：课程、题库、作业考试、判题、评分、学情、AI 出题
deck/tools/               # 工具注册表（含 my_learning、judge_code、search_knowledge 等）
deck/web/static/          # 学生端 / 教师端 / 管理后台页面
deck/web/app.py           # FastAPI 页面与聊天 API
deck/web/admin.py         # 管理员/教师后台 API
scripts/                  # 种子数据、FunctionGraph 部署、OBS 同步、冒烟测试
deploy/                   # systemd 定时同步示例
tests/                    # pytest
docs/                     # 设计、复现、安全、工具说明
```

---

## 9. 测试与 CI

```bash
pytest -q          # 当前 246 passed
ruff check .
```

GitHub Actions 在 `main` 上运行：

- `ruff check .`
- Python 3.11 / 3.12 全量测试
- Docker build

---

## 10. 安全与合规

- 仓库不包含任何真实 API Key、云凭据、服务器地址或学生隐私数据
- `.env`、`.cache/`、上传产物、管理员配置均在 `.gitignore` 中
- 教师只能访问自己创建的课程；管理员才可跨课程管理
- 学生只能看到样例测试点，隐藏测试点仅教师/管理员可见
- 判题在 FunctionGraph（或本地受限子进程）运行，学生代码不进入主进程
- 应用日志 / HTTP 访问日志通过华为云 LTS Producer SDK 异步上报，LTS 不可用时自动回退本地日志
- 用户反馈模块已移除，系统后台统一复用当前项目管理界面，不再提供旧 Agent Deck 后台
- AI 助教只查当前登录用户自己的学习数据；参考答案只用于内部判断，不直接下发
- 演示数据使用假名；比赛环境与生产环境隔离

更细的安全说明见 [`docs/SECURITY.md`](docs/SECURITY.md)。

---

## 11. 文档

| 文档 | 内容 |
|---|---|
| [`docs/design/reproduce.md`](docs/design/reproduce.md) | 新环境复现步骤 |
| [`docs/design/2026-11-18-codementor-design.md`](docs/design/2026-11-18-codementor-design.md) | 技术方案与设计 |
| [`docs/design/env-inventory.md`](docs/design/env-inventory.md) | 比赛环境资源清单（脱敏） |
| [`docs/ADMIN.md`](docs/ADMIN.md) | 管理后台说明 |
| [`docs/TOOLS.md`](docs/TOOLS.md) | 工具清单与开发方式 |
| [`docs/KNOWLEDGE-BASE.md`](docs/KNOWLEDGE-BASE.md) | 知识库/讲义检索 |
| [`docs/SECURITY.md`](docs/SECURITY.md) | 安全边界与凭据管理 |

---

## 12. 许可与上游

- 基线项目：[Agent-Deck](https://github.com/ggxj-php/Agent-Deck)（MIT）
- 本仓库保留上游 [`LICENSE`](LICENSE)，新增代码同样以 MIT 发布
- 上游能力（登录、多会话、SSE、工具循环、知识库、画图、后台）见上游 README

---

## 13. 仓库地址

- GitHub：<https://github.com/ggxj-php/codementor>
- Gitee：<https://gitee.com/ggxj-php/codementor>

如果这个项目对你有帮助，欢迎 Star ⭐
