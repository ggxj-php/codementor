# 码上学 CodeMentor

**第十一届华为 ICT 大赛（2026-2027）· 创新赛 · 赛题 1「基于华为云产品打造 AI 创新应用」参赛项目**

码上学是一套面向高校计算机专业课程的 **AI 学习助教 + 班级教学平台**。  
它不只回答问题，而是把「课程、讲义、题库、作业/考试、判题、学情」串成闭环，让 AI 能基于学生自己的学习记录讲题，让教师能看到真实的过程数据。

---

## 1. 项目要解决什么问题

计算机基础课普遍存在三个断点：

- **学生自习缺反馈**：看答案看不懂，问通用 AI 又容易直接要答案，缺少「先思考、再提示」的过程。
- **教师缺过程数据**：只有分数，看不到某道题、某个知识点卡在哪里。
- **AI 使用缺边界**：AI 代写难发现，隐藏测试点容易泄露，教师之间、学生之间的数据容易串。

码上学把 AI 助教、课程题库、作业考试、判题和学情看板放在同一套系统里，并用华为云承担模型推理、代码判题、日志与对象存储等关键能力。

---

## 2. 核心功能

### 学生端

- 首页学习工作台、课程列表、今日计划
- 课程章节 / 知识点 / 原题练习
- 单选、多选、填空、简答、编程题；LaTeX 公式渲染
- 考试/作业：开始页、倒计时、草稿、截止/切屏/粘贴强制交卷
- 成绩与答卷：客观题即时判分、编程题测试点判题、简答题评分、AI 可疑率
- 错题本：练习错题 + 考试/作业错题统一进入
- AI 助教：讲题、引用讲义、查看**本人**错题/考试/作业后针对性讲解

### 教师端

- 创建和管理自己的课程、章节、题库
- AI 批量出题：选择/多选/填空/简答/编程，难度按可编辑比例分配
- 编程题样例测试 + 隐藏测试点；学生只能看样例
- 组卷、作业/考试设置、截止时间、防粘贴、切屏限制
- 客观题自动判分、编程题判题、简答题 AI/人工复核
- 班级学情、成绩、知识点热力图、AI 可疑率
- 教师注册需管理员审批；教师不能管理其他教师课程

### 管理员

- 全局课程、题库、用户管理
- 教师注册审批/拒绝
- 华为云服务状态：MaaS、FunctionGraph、OBS、LTS
- 系统管理入口 `/admin/system`，与当前项目管理界面一致

---

## 3. AI 助教如何工作

```text
学生提问
  └─ Agent（SSE 流式）
       ├─ search_knowledge   检索课程讲义，回答带出处
       ├─ my_learning        查询当前用户自己的错题/考试/作业/待办
       ├─ judge_code         运行代码，检查样例与测试点
       └─ draw_diagram       画树、流程图、结构图
```

`my_learning` 的关键约束：

- 只读，只查当前登录用户
- 返回题目、选项、学生答案、得分/错因
- 简答题即使高分也返回，便于讲「为什么扣分」
- 内部参考答案/讲解只用于模型判断和设计提示，**不直接展示给学生**

---

## 4. 华为云关键路径

| 华为云产品 | 在本项目中的作用 | 代码位置 |
|---|---|---|
| **MaaS / ModelArts Studio** | 对话、出题、简答评分、AI 可疑率复核 | `deck/llm.py`、`deck/edu/agents.py` |
| **FunctionGraph** | 学生代码判题：隐藏测试点、限时限额、无公网 | `deck/edu/cloud.py`、`scripts/functiongraph_judge/` |
| **OBS** | 讲义、产物、数据库备份同步 | `deck/edu/cloud.py`、`scripts/obs_sync.py` |
| **LTS** | 应用日志 + HTTP 访问日志异步上报 | `deck/edu/lts_log.py` |
| **Flexus 应用服务器 L 实例** | FastAPI + Nginx + SQLite 运行环境 | `Dockerfile`、`docker-compose.yml` |

本地开发没有云环境时，判题自动回退本地受限子进程，日志回退本地文件；比赛环境通过环境变量启用全部华为云能力。

### 架构

```text
浏览器 / 手机 WebView
        │ HTTP（演示环境）
        ▼
      Nginx（80）
        │ 反向代理 127.0.0.1:8000
        ▼
     FastAPI（SSE + 页面 + 教育域 API）
        ├── SQLite（课程/题库/提交/学情）
        ├── MaaS ─────────── 模型推理
        ├── FunctionGraph ── 代码判题
        ├── OBS ──────────── 讲义 / 产物 / 备份
        └── LTS ──────────── 应用与访问日志
```

---

## 5. 技术栈

- 后端：Python 3.10+、FastAPI、Uvicorn、SQLite
- 前端：原生 HTML/CSS/JS、SSE、MathJax
- AI：OpenAI 兼容接口、工具调用、可配置 thinking / max_tokens / 超时
- 判题：华为云 FunctionGraph / 本地受限子进程
- 日志：华为云 LTS Producer SDK，失败自动回退本地
- 部署：Docker / systemd + Nginx
- 测试：pytest、ruff、GitHub Actions（Python 3.11 / 3.12 + Docker build）

---

## 6. 本地运行

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

`.env` 最少配置：

```dotenv
DEEPSEEK_API_KEY=<key>
DEEPSEEK_BASE_URL=<openai-compatible-base>
DEEPSEEK_MODEL=<model>
TAFFY_ADMIN_NAME=admin
TAFFY_ADMIN_PASSWORD=<strong-password>
```

启动：

```bash
python -m deck.web
# http://127.0.0.1:8000/login
```

比赛环境额外配置 FunctionGraph / OBS / LTS，见 [部署与配置](docs/DEPLOYMENT.md)。

---

## 7. 演示路径

1. 管理员登录，审批一个教师账号
2. 教师登录，新建课程/章节，AI 批量出题，发布考试
3. 学生加入课程，完成练习/考试，查看成绩与错题
4. 学生打开 AI 助教，问「我最近有哪些错题」「数据结构考试错哪了」
5. 教师查看学情、答卷、隐藏测试点、AI 可疑率

详细脚本见 [演示流程](docs/DEMO.md)。

---

## 8. 工程状态

- 当前实现：学生端、教师端、管理员端、AI 助教、作业考试、判题、学情、华为云接入
- 本地测试：`246 passed`
- CI：GitHub Actions `ruff`、Python 3.11/3.12 测试、Docker build
- 服务默认只监听 `127.0.0.1:8000`，由 Nginx 对外提供 80（HTTPS 可选）

```bash
pytest -q
ruff check .
```

---

## 9. 安全与边界

- 仓库不包含真实 API Key、云凭据、服务器地址、学生隐私数据
- `.env`、`.cache/`、上传产物、管理员配置均被忽略
- 教师只能管理自己创建的课程；管理员才可跨课程管理
- 学生只能看样例测试点，隐藏测试点仅教师/管理员可见
- 学生代码在 FunctionGraph 或受限子进程运行，不进入主进程
- AI 助教只查当前用户的数据；内部参考答案不直接下发
- 应用/访问日志上报华为云 LTS，LTS 不可用时回退本地

详见 [安全设计](docs/SECURITY.md)。

---

## 10. 目录

```text
deck/                     # FastAPI 应用、AI 助教、工具、页面
deck/edu/                 # 教育域：课程/题库/考试/判题/学情/AI 评分
deck/web/static/          # 学生端、教师端、管理后台页面
scripts/                  # FunctionGraph 部署、OBS 同步、种子数据
third_party/              # 华为云 LTS Producer SDK
tests/                    # pytest
docs/                     # 架构、功能、部署、演示、安全
```

---

## 11. 项目文档

| 文档 | 内容 |
|---|---|
| [架构设计](docs/ARCHITECTURE.md) | 系统架构、模块、数据流、华为云服务 |
| [功能说明](docs/FEATURES.md) | 学生/教师/管理员能力与业务流程 |
| [部署与配置](docs/DEPLOYMENT.md) | 本地/生产部署、华为云环境变量、LTS/FunctionGraph |
| [演示流程](docs/DEMO.md) | 比赛现场演示步骤 |
| [安全设计](docs/SECURITY.md) | 权限、判题隔离、隐藏测试、凭据与日志 |

---

## 12. 开源说明

本项目基于开源项目 [Agent-Deck](https://github.com/ggxj-php/Agent-Deck) 二次开发，保留其 MIT 许可；教育域、班级教学、作业考试、华为云判题/日志等为本项目新增。

## 13. 仓库

- GitHub：<https://github.com/ggxj-php/codementor>
- Gitee：<https://gitee.com/ggxj-php/codementor>
