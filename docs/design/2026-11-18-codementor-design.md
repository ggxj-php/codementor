> **历史设计文档 / 计划稿。** 当前已实现的功能、角色、接口与部署说明以仓库根 `README.md` 和 `docs/ADMIN.md`、`docs/CUSTOMIZE.md` 为准；本文保留当时的设计取舍。

# CodeMentor（码上学）· 华为 ICT 2026-2027 创新赛 · 赛题 1 技术方案

> 版本：v0.1（设计稿，待确认）
> 日期：2026-11-18
> 基线：`ggxj-php/Agent-Deck` @ `e4eb47d`（已 fork 到私有仓库 `ggxj-php/codementor`，打 tag `baseline-e4eb47d`；Gitee 同名私有镜像）
> 本文不含任何账号、密钥、服务器地址；文档里的 `<MAAS_API_KEY>` 之类全部是占位符。

---

## 0. 一页摘要

**作品**：面向计算机专业核心课程的「可解释 AI 学习助教」。不是聊天机器人——它读教材、跑代码、画图讲解、诊断错因、更新掌握度、给教师出班级看板，每一步都留证据。

**12 天 MVP（只做这些）**：

| 维度 | 范围 |
|---|---|
| 课程 | 1 门：《数据结构与算法》· 第 3 章「树与二叉树」 |
| 题库 | 20 题：8 选择 + 4 填空 + 6 编程 + 2 综合 |
| 工具 | 3 个：知识库检索 `search_knowledge`、代码判题 `judge_code`、画图 `draw_diagram` |
| Agent | 3 个角色：Tutor（苏格拉底式讲解）、Grader（判题 + 错因）、Planner（掌握度 + 路径） |
| 数据 | 1 个演示班级（8 名假数据学生 + 3 个真实演示账号） |
| 页面 | 课程首页、练习工作台、教师看板（+ 复用登录/会话） |
| 评测 | 20 题评测：普通模型直答 vs 本作品，含代码通过率 |

**华为云关键路径（不是「部署在 ECS 上」）**：

1. **ModelArts Studio（贵阳一）**：所有 Tutor / Grader / Planner 推理与 `bge-m3` 向量化；
2. **GaussDB**：课程、题库、隐藏测试、学习事件、掌握度，教师看板的聚合全部走 SQL；
3. **OBS**：教材讲义、隐藏测试、画图产物、评测报告、SQLite 备份；
4. **FunctionGraph**：学生代码判题（无公网 VPC、限时限额）；
5. **LTS / APM / IAM + DEW / CES**：日志、链路、凭据、告警，作为技术复合性与安全证据。

**当前状态**：基线已拉取并跑通代码阅读；私有仓库已建；本文是待确认的设计稿。确认后按第 7 节 Day 1 开始。

---

## 1. 需求与边界

### 1.1 硬约束（用户与赛题已给定）

| # | 要求 | 本方案的落实 |
|---|---|---|
| 1 | 比赛用**独立**华为云环境，不复用任何现有生产服务器、域名、账号、API key | 新建比赛专用华为云账号/子账号与 VPC；全部资源命名 `codementor-*`；演示只用 EIP，不碰生产域名；`docs/design/env-inventory.md` 只登记资源名与用途，不登记密钥 |
| 2 | token / key / 服务器信息不进仓库、文档、比赛材料 | 仓库只提交 `.env.example` 与占位符；密钥进 DEW 或 ECS 上 600 权限环境文件；CI 前跑 `scripts/check_secrets.py`；材料里截图前打码 |
| 3 | 华为云产品进**关键路径** | 见 §4.2：推理、教育数据、对象存储、判题、观测 5 条链路都依赖华为云服务，去掉任何一条功能就不可用 |
| 4 | 12 天能演示的 MVP | 见 §0 与 §7，P0 之外一律砍掉 |
| 5 | 基线用 `e4eb47d` | 已 checkout 并打 tag；后续改动都在此之上，不引入生产分支内容 |

### 1.2 MVP 验收定义（做到这些就演示）

- 学生登录 → 选课 → 打开第 13 题（前序遍历代码题）→ 提交错误代码 → Grader 返回失败用例与错因 → Tutor 分三级提示（不直接给答案）并引用讲义原文 → 学生改对 → 掌握度 +Δ → 画图解释树结构。
- 教师登录 → 看板看到班级提交数、通过率、高频错题 Top 5、薄弱知识点热力图、单个学生进度。
- 20 题评测脚本跑出「普通模型直答 vs 本作品」对比表，指标可复现。
- 华为云控制台截图为证：MaaS 模型服务、GaussDB 表、OBS 桶、FunctionGraph 函数、LTS 日志。

### 1.3 非目标（明确不做，防止 12 天翻车）

- 不做多课程、多学校、多租户 SaaS；
- 不做完整在线判题系统（不支持任意语言/任意题、不做比赛排名）；
- 不做移动 App（基线有安卓分支，比赛不碰）；
- 不做支付、社交、视频生成（服务器上的视频功能不进比赛仓库）；
- 不做 Ascend 自建推理集群（成本与时间都不允许，MaaS 已覆盖）；
- 不做 CCE/K8s（12 天用 ECS + Docker；CCE 只作为答辩里的演进路线）。

### 1.4 成功标准

1. 演示零卡点：3 分钟内完整跑通「讲题 → 判题 → 错因 → 画图 → 看板」；
2. 评测有数据：20 题上首答正确率、引导后正确率、代码通过率三项均高于普通模型直答（目标 +15pp 以上，实际以结果为准）；
3. 架构可答辩：每个华为云产品能说清「在哪个请求里、失败会怎样、证据在哪」；
4. 可复现：新机器按 `docs/design/reproduce.md` 30 分钟内起服务（密钥由评委环境提供）。

---

## 2. 基线现状核实（Agent-Deck @ e4eb47d）

先读代码再定方案，以下都是仓库里真实存在的能力，不是想象：

| 能力 | 代码位置 | 可复用性 | 需要改/注意 |
|---|---|---|---|
| 登录/注册/邀请码/验证码 | `deck/auth.py`、`deck/web/app.py` | 直接复用 | MVP 关闭公开注册，只留演示账号 |
| 多会话 + SQLite 持久化 | `deck/db.py`、`deck/store.py` | 直接复用 | 会话历史继续放 SQLite，不上 GaussDB |
| SSE 流式 + 断线续传 + 后台生成 | `deck/web/live.py`、`app.py:/api/chat` | 直接复用 | 新增 `cite`、`role` 事件（向后兼容） |
| 工具循环（模型→工具→模型） | `deck/core.py`、`deck/tools/__init__.py` | 直接复用 | 新增 `judge_code` 工具与 `edu` 工具组 |
| 知识库 RAG（BM25 + 可选向量） | `deck/kb/` | 复用 | 语料从本地 `knowledge/` 换成 OBS 同步目录；向量走 MaaS `bge-m3` |
| 结构化画图（流程图/树图/ER 等） | `deck/tools/diagram.py` | 直接复用 | 产物额外上传 OBS |
| 后台管理（模型/Key/工具开关/用量） | `deck/web/admin.py` | 复用 | 比赛环境把 `/admin` 限制在内网/教师账号 |
| Dockerfile + Compose | `Dockerfile`、`docker-compose.yml` | 复用 | ECS 上以非 root 用户跑 |
| 测试 | `tests/`（基线声称 192 passed） | 复用 | Day 1 复跑确认；新增教育域测试 |

**三个必须提前处理的坑（读代码发现）**：

1. `deck/config.py` 的 `CORE_PROMPT` 强制「每条回复 2~3 张表情包」，并允许联网搜索。教育场景必须换成 `EDU_CORE_PROMPT`：禁表情包、禁无关联网、必须引用讲义、先提示后答案。实现上给 `DeckAgent` 加 `edu_role`，系统提示词按角色拼装，不改全局人设。
2. 系统提示词来自 `settings.system_prompt()` → `persona.build_prompt()`，而 persona 是**全局当前身份卡**，不随会话切换。所以三角色不能靠换 persona 实现，必须按请求注入角色提示词。
3. `knowledge/` 在 `.gitignore` 里且仓库不带语料。比赛必须自己写讲义（避免版权问题），放进 OBS 再同步到本地目录；否则 RAG 无内容可查。
4. `run_code` 不是安全沙箱（`docs/SECURITY.md` 也写明）。比赛判题必须走 FunctionGraph（或 ECS 上的受限 Docker），不能把 `run_code` 暴露给学生输入。

---

## 3. 技术选型

### 3.1 选型总表

| 层 | 选择 | 理由 | 被否决的选项 |
|---|---|---|---|
| 应用底座 | fork Agent-Deck（FastAPI + 原生 JS + SQLite） | 登录/会话/SSE/工具循环/知识库/画图/后台全现成，12 天里省 1~2 周；MIT 许可，基线与比赛作品可复现 | 从零 Next.js（来不及）；Dify/Coze（华为云关键路径弱，难讲技术复合性） |
| 后端语言 | Python 3.12 | 与基线一致，SDK 生态全（华为云 SDK、OpenAI、OBS） | Node/Go（重写成本高） |
| 前端 | 原生 HTML/CSS/JS + SSE，新增 3 个页面 | 复用现有 `index.html`/`app.js` 的连接与流式渲染；无构建链，ECS 直接发静态文件 | React/Vue SPA（多一套构建与联调，12 天不值得） |
| 模型推理 | **ModelArts Studio（西南-贵阳一）**，OpenAI 兼容接口 | 托管盘古/DeepSeek，按 token 计费、不用不计费；改 `base_url` + `model` 即可接，代码几乎零改动；是「华为云在关键路径」的核心证据 | 直连外部模型（违反赛题导向）；ModelArts 自建在线服务（Ascend 规格与成本 12 天难控，留 P2） |
| 向量化 | MaaS `bge-m3` embedding | 知识库语义检索，和推理同平台；也可关掉退回 BM25 | 本地小模型（ECS CPU 慢）；GaussDB 向量（兼容性风险，见下） |
| 教育域数据库 | **GaussDB 开发者版**（免费试用 1 个月）；同区 RDS for PostgreSQL 作为保底 | 赛题 1 要「数据」亮点；课程/题库/事件/掌握度都适合关系库聚合 | 全放 SQLite（技术复合性低）；MySQL（华为云有，但 GaussDB 更贴赛题） |
| 会话历史 | 继续 SQLite（ECS 本地卷），每日备份到 OBS | 会话是 OpenAI 消息 JSON，查询需求低；避免把聊天全搬库的迁移风险 | 全量迁 GaussDB（12 天风险大，答辩可讲取舍） |
| 对象存储 | **OBS 私有桶** | 讲义/隐藏测试/产物/评测/备份；官方 Python SDK + 预签名 URL | 本地磁盘（无持久化证据）；S3 兼容存疑，不用 S3 SDK，用 OBS SDK |
| 判题沙箱 | **FunctionGraph**（Python 3.12 运行时） | 无公网 VPC、超时/内存可控、按调用计费；是「代码执行」关键路径 | ECS 本地 `run_code`（不安全）；CCE 沙箱（12 天过重）；CCE+containerd（答辩演进路线） |
| 部署 | **ECS + Docker Compose**（2C4G 起，贵阳一） | 一个镜像、一条 compose，Day 1 就能对外；与 MaaS 同区 | CCE（控制面费用 + 学习成本）；Serverless 容器（调试不便） |
| 日志/链路 | **LTS**（ICAgent 采集）+ **APM**（OpenTelemetry） | 免费额度够 Demo；答辩能展示「调用链 + 日志检索」 | 自建 ELK（占资源，没华为云证据） |
| 密钥 | **IAM 子账号 + ECS 委托 + DEW/CSMS** | 代码零密钥；ECS 通过委托拿临时凭证访问 OBS/FunctionGraph，模型 Key 从 DEW 读 | AK/SK 写 `.env`（只作 P1 降级，且文件 600、不入库） |
| CI/CD | **CodeArts Repo（导入 GitHub）+ 流水线 → SWR** | 可复现性证据；P2，不影响主流程 | 只用 GitHub Actions（没有华为云证据） |
| 缓存/限流 | 本地令牌桶（基线已有） | 单机 Demo 够用；DCS Redis 只作 P2 | 一上来上 Redis（多一个故障点） |

### 3.2 六个关键决策（含回退条件）

**决策 1：区域统一选「西南-贵阳一」**
- 原因：ModelArts Studio 预置模型目前仅贵阳一可用（官方文档，2026-11 核实）；跨区调模型会多一跳，且 GaussDB/OBS/FunctionGraph 与 ECS 同区最稳。
- 风险：GaussDB 开发者版在该区是否可开通需 Day 1 在控制台确认。
- 回退：GaussDB 不可用 → 同区 **RDS for PostgreSQL**，表结构不变（`edu` schema 用标准 SQL，不依赖 GaussDB 专有语法）；文档与答辩如实说明取舍。

**决策 2：推理走 ModelArts Studio 托管（不自建 Ascend）**
- 原因：12 天内不可能自己搭昇腾集群；MaaS 的 OpenAI 兼容接口让 `deck/llm.py` 只改配置。
- 注意：base_url 用 OpenAI 兼容路径（`https://api.modelarts-maas.com/openai/v1`），模型名以控制台为准，不硬编码；API Key 创建后可能需等待生效。
- 回退：MaaS 限流/不可用 → 临时切 ModelArts 在线服务（P2 预案），绝不把外部模型当主路径。

**决策 3：判题放 FunctionGraph，Python 优先**
- 原因：学生输入代码 = 不可信输入，必须在隔离环境跑；FunctionGraph 默认无公网、限时限额，正好符合 `docs/SECURITY.md` 的边界要求。
- 限制：Python 3.12 运行时；单测 2s、总 20s、内存 256MB；函数需预热避免冷启动。
- 回退：函数超时/冷启动影响演示 → ECS 上 `docker run --network none --memory 256m --cpus 1 --pids-limit 64` 受限容器，功能不变、少一个华为云证据点（仅应急）。

**决策 4：教育域数据进 GaussDB，聊天历史留 SQLite**
- 原因：教育数据要聚合（教师看板、掌握度），关系库 + SQL 是答辩能讲清楚的；聊天历史是消息 JSON，SQLite 足够。
- 风险：GaussDB 与 PostgreSQL 只部分兼容，`psycopg2` 不保证能连（官方主打 Oracle 兼容）；必须用 GaussDB/openGauss 连接器。向量检索不保证兼容 pgvector → MVP 不在 GaussDB 里做向量，向量索引放应用侧（numpy 余弦），语料规模小完全够。
- 回退：见决策 1。

**决策 5：课程选《数据结构与算法 · 树与二叉树》**
- 原因：树/遍历天然适合画图（`draw_diagram` 的 tree/flow 引擎）、代码判题测试用例好写、错因分类有代表性（递归边界、BST 上下界、遍历顺序）。
- 替代：程序设计基础（C/Python）也可以，但 C/C++ 判题需自定义镜像，12 天风险高。
- 回退：若 Day 5 判题受阻，把 6 道编程题缩到 4 道 Python + 2 道「读代码找错」，不影响 20 题规模。

**决策 6：前端新增独立页面，不改造聊天页**
- 原因：聊天页 2000+ 行 JS，动它风险高；新页面复用 `/api/chat` 的 SSE 连接与渲染逻辑即可。
- 做法：`/study`、`/study/practice/{id}`、`/teacher` 三个静态页 + 一个共享 `edu.js`；`/` 保留为「自由问答」，导航里降级。

### 3.3 明确不采用

- **AgentArts / ModelEngine**：赛题 2/3 的平台，赛题 1 只作加分。12 天不引入（避免多一个平台依赖），答辩口头说明「可演进」。
- **CCE**：控制面费用 + 运维复杂度，12 天不划算。
- **GaussDB 向量检索**：兼容性风险，MVP 不用。
- **视频/数字人**：服务器本地功能，不进比赛仓库。

---

## 4. 华为云架构

### 4.1 架构图

![CodeMentor 华为云架构](architecture.png)

> 源文件：`docs/design/render_arch.py`（Pillow 生成，文案/坐标可直接改）。改完运行 `python3 docs/design/render_arch.py` 重新生成 PNG。

### 4.2 产品清单与「关键路径」证据

| 华为云产品 | 在请求里的位置 | 去掉会怎样 | 演示/答辩证据 |
|---|---|---|---|
| **ModelArts Studio** | 每次 Tutor 讲解、Grader 错因、Planner 计划、知识库向量化 | 三个 Agent 全部不可用 | 控制台模型服务、调用日志、`/api/edu/health` 返回 `model: ok` |
| **GaussDB** | 课程/题面/隐藏测试读取、提交落库、掌握度更新、教师看板聚合 | 学生看不到题、教师看不到数据 | 控制台表结构、慢 SQL/聚合截图、健康检查 `db: ok` |
| **OBS** | 启动时同步讲义、画图产物上传、隐藏测试读取、每日备份、评测报告归档 | 知识库为空、产物丢失、无备份 | 桶/对象列表、生命周期规则、预签名访问日志截图 |
| **FunctionGraph** | 每次代码判题 | 代码题无法判分 | 函数配置（内存/超时/VPC）、调用次数与耗时监控 |
| **LTS** | 应用日志、判题日志、访问日志 | 能跑，但无观测证据（技术复合性扣分） | 日志检索结果、告警规则 |
| **APM** | Tutor 一次对话的调用链（前端→API→MaaS→DB） | 同上 | 链路拓扑、慢调用 |
| **IAM + DEW/CSMS** | ECS 委托取临时凭证；模型 Key/DB 口令托管 | 密钥只能落盘，安全证据缺失 | 子账号权限、委托、凭据列表（不截内容） |
| **CES** | ECS/函数/DB 指标与预算告警 | 无告警证据 | 告警规则与历史 |
| **CodeArts + SWR** | 代码托管镜像 + 构建镜像推 SWR（P2） | 仍可手动部署 | 流水线运行记录 |

> 答辩口径：**推理、数据、存储、判题、观测 5 条链路都在华为云上**，不是「把聊天机器人放 ECS」。

### 4.3 三条主数据流

**① 讲题（Tutor）**
```
浏览器 → /api/edu/chat {role:"tutor", exercise_id}
  → FastAPI 组装 EDU_CORE_PROMPT + Tutor 提示词 + 题面/上次提交
  → MaaS 推理（OpenAI 兼容，SSE 转发）
  → [可选] search_knowledge → 本地索引（讲义来自 OBS，向量来自 bge-m3）→ cite 事件
  → [可选] draw_diagram → SVG artifact → 上传 OBS
  → 落库 learning_events（GaussDB）
```

**② 判题（Grader）**
```
POST /api/edu/attempts {exercise_id, code}
  → 服务端从 GaussDB 取隐藏测试（不返回前端）
  → 调 FunctionGraph judge_code（VPC 无公网，逐用例 subprocess，限时限额）
  → 返回 {passed, failed_cases, stderr...} → 落 attempts 表
  → 调 MaaS 做错因分类（输入：题面+代码+失败用例+编译错误，输出结构化 JSON）
  → 更新 mastery（EWMA）→ 返回前端
```

**③ 看板（Planner/教师）**
```
GET /api/edu/teacher/classes/{id}/overview
  → GaussDB 聚合 SQL（按题/按知识点/按学生）
  → 返回 JSON，前端渲染表格 + 热力图
GET /api/edu/me/plan → Planner 读 mastery + 最近 attempts → MaaS 生成 3 条建议（规则兜底）
```

### 4.4 独立比赛环境规范

| 项 | 规范 |
|---|---|
| 账号 | 比赛专用华为云账号（或学校提供的比赛项目）；**不复用**现有生产账号；不共用生产 IAM 用户 |
| 区域 | 西南-贵阳一（与 MaaS 同区）；所有资源同区，不开跨区 |
| 网络 | 1 个 VPC + 1 个子网；ECS 绑 EIP；安全组只开 443（演示可临时开 80 跳转）；GaussDB 只允许 VPC 内网访问；FunctionGraph 配 VPC（无 NAT → 无公网） |
| 命名 | `codementor-<env>-<svc>`，env ∈ {demo, test}；标签 `project=codementor`、`env=demo`、`owner=<student>` |
| 密钥 | 不入库、不截图、不进文档；模型 Key 进 DEW；DB 口令进 DEW 或 ECS 环境文件（600）；ECS 用委托访问 OBS/FunctionGraph，避免 AK/SK 落盘 |
| 域名 | 不使用任何现有生产域名；演示直接用 EIP；如必须域名，注册测试域名且不写进材料 |
| 数据 | 学生数据全部假名（`student01`…）；不导入真实姓名/学号/手机号 |
| 费用 | 预算告警 300/500 元；比赛结束前降配/释放，截图归档 |
| 资源清单 | `docs/design/env-inventory.md` 只写资源名/区域/用途/负责人，**不写 IP、账号、密钥** |

### 4.5 成本估算（12 天，按量/试用，实际以控制台为准）

| 资源 | 规格 | 估算 |
|---|---|---|
| ECS | 2C4G / 40G 系统盘，按需 12 天 | ¥150–300 |
| EIP | 按带宽 5Mbps | ¥30–60 |
| GaussDB 开发者版 | 4U16G/200GB，免费试用 1 个月 | ¥0（超出试用期则改用 RDS PG 小规格 ~¥200/月） |
| ModelArts Studio | 按 token，评测+演示约数百万 token | ¥20–100 |
| OBS | <5GB 标准存储 | <¥5 |
| FunctionGraph | 免费额度内（调用量小） | ¥0 |
| LTS | 500MB/月免费额度 | ¥0 |
| APM/CES | 基础 | ¥0–30 |
| **合计** | | **约 ¥250–500** |

> 不选 CCE 的直接原因：最小集群控制面费用就高于上述总和。

### 4.6 事实核对（2026-11-18 查官方文档）

| 结论 | 状态 | 来源 |
|---|---|---|
| MaaS 预置 openPangu / DeepSeek / GLM / qwen-image / bge-m3，OpenAI 兼容 base_url `https://api.modelarts-maas.com/openai/v1`，按 token 计费 | 已确认 | support.huaweicloud.com/bestpractice-maas/…、model-list-maas/… |
| MaaS 仅「西南-贵阳一」 | 已确认 | 同上 |
| GaussDB 开发者版 4U16G/200GB 免费 1 个月；官方主打 Oracle 兼容，与 PostgreSQL 部分兼容，psycopg2 不保证可用；向量能力不保证兼容 pgvector | 部分确认 | huaweicloud.com/product/gaussdb.html |
| FunctionGraph 支持 Python 3.6/3.9/3.10/3.12、自定义镜像；超时 3s–259200s（同步调用上限 15 分钟）；内存 128MB–10GB；默认无公网 | 已确认 | support.huaweicloud.com/…/functiongraph_01_1828.html |
| OBS 有官方 Python SDK、预签名 URL、生命周期；标准存储 ¥0.099/GB/月 | 部分确认 | huaweicloud.com/product/obs.html |
| LTS 每月 500MB 免费额度；APM 2.0 支持 OpenTelemetry | 部分确认 | huaweicloud.com/product/lts.html、/apm.html |
| IAM 委托 + CSMS Python SDK 可用 | 部分确认 | support.huaweicloud.com/sdkreference-dew/… |
| CodeArts 支持 Git URL 导入（含 GitHub）、体验版 | 部分确认 | huaweicloud.com/product/codearts.html |
| CCE 计费 = 集群费 + IaaS，不适合 12 天 Demo | 已确认 | support.huaweicloud.com/…/cce_faq_00101.html |

> Day 1 必须在控制台复核：GaussDB 在贵阳一是否可开通、MaaS 模型名与 Key 生效时间、FunctionGraph 贵阳一可用性。复核结果回填本节。

---

## 5. 数据模型（GaussDB）

### 5.1 分工

- **GaussDB（`edu` schema）**：课程、章节、题目、隐藏测试、提交、掌握度、学习事件、评测结果。
- **SQLite（ECS 本地卷）**：用户、登录 token、会话、消息、产物索引（沿用基线表）。
- **跨库关联**：GaussDB 里只存 `user_id`（来自 SQLite 的自增 id），不做外键；教师看板按 `user_id` 聚合后用 SQLite 补昵称。

### 5.2 DDL 草案（标准 SQL，不依赖 GaussDB 专有语法）

```sql
CREATE SCHEMA IF NOT EXISTS edu;

CREATE TABLE edu.classes (
  id            BIGINT PRIMARY KEY,
  name          VARCHAR(64) NOT NULL,
  course_id     BIGINT NOT NULL,
  teacher_user_id BIGINT NOT NULL,
  term          VARCHAR(32),
  created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE edu.enrollments (
  class_id  BIGINT NOT NULL,
  user_id   BIGINT NOT NULL,
  role      VARCHAR(16) DEFAULT 'student',   -- student / teacher
  PRIMARY KEY (class_id, user_id)
);

CREATE TABLE edu.courses (
  id        BIGINT PRIMARY KEY,
  name      VARCHAR(128) NOT NULL,
  description TEXT,
  kb_prefix VARCHAR(256),                     -- OBS 里对应教材前缀
  status    VARCHAR(16) DEFAULT 'active'
);

CREATE TABLE edu.chapters (
  id        BIGINT PRIMARY KEY,
  course_id BIGINT NOT NULL,
  title     VARCHAR(128) NOT NULL,
  order_no  INT NOT NULL,
  kp_tags   VARCHAR(512)                      -- 逗号分隔知识点，MVP 不用数组类型
);

CREATE TABLE edu.exercises (
  id           BIGINT PRIMARY KEY,
  chapter_id   BIGINT NOT NULL,
  type         VARCHAR(16) NOT NULL,          -- choice / fill / code / analysis
  stem         TEXT NOT NULL,
  options      TEXT,                          -- JSON 字符串
  answer_key   TEXT,                          -- JSON（选择/填空的标准答案）
  starter_code TEXT,
  difficulty   INT DEFAULT 2,
  kp_tags      VARCHAR(512),
  source_ref   VARCHAR(256),                  -- 讲义出处，如 ds-tree.md#§3.2
  is_public    BOOLEAN DEFAULT TRUE
);

CREATE TABLE edu.exercise_tests (
  id           BIGINT PRIMARY KEY,
  exercise_id  BIGINT NOT NULL,
  input        TEXT,
  expected     TEXT,
  is_sample    BOOLEAN DEFAULT FALSE,
  order_no     INT DEFAULT 0
);

CREATE TABLE edu.attempts (
  id           BIGINT PRIMARY KEY,
  user_id      BIGINT NOT NULL,
  exercise_id  BIGINT NOT NULL,
  answer       TEXT,                          -- 代码或答案 JSON
  verdict      VARCHAR(16),                   -- pass / fail / error / partial
  score        NUMERIC(5,2),
  failed_cases INT DEFAULT 0,
  error_class  VARCHAR(32),                   -- 错因分类
  judge_ms     INT,
  hint_level   INT DEFAULT 0,                 -- 提交前用到的最高提示级别
  duration_ms  INT,
  created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_attempts_user_ex ON edu.attempts(user_id, exercise_id);
CREATE INDEX idx_attempts_ex ON edu.attempts(exercise_id);

CREATE TABLE edu.mastery (
  user_id    BIGINT NOT NULL,
  kp         VARCHAR(64) NOT NULL,
  score      NUMERIC(4,3) DEFAULT 0,          -- 0~1，EWMA
  attempts   INT DEFAULT 0,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id, kp)
);

CREATE TABLE edu.learning_events (
  id         BIGINT PRIMARY KEY,
  user_id    BIGINT NOT NULL,
  event_type VARCHAR(32) NOT NULL,            -- view_exercise / hint / submit / judge / plan
  payload    TEXT,                            -- JSON
  ts         TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_events_user_ts ON edu.learning_events(user_id, ts);

CREATE TABLE edu.eval_runs (
  id         BIGINT PRIMARY KEY,
  name       VARCHAR(128),
  metrics    TEXT,                            -- JSON 汇总
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 5.3 掌握度算法（简单、可解释、能写进答辩）

```
对一次提交：
  base = 1.0（pass） / 0.0（fail）
  hint_penalty = 0.15 × hint_level
  delta = (base - 0.15×hint_level) - mastery[kp]
  mastery[kp] = clamp(mastery[kp] + 0.35 × delta, 0, 1)
  attempts[kp] += 1
```
- 只更新题目 `kp_tags` 对应的知识点；
- `hint_level` 由 Tutor 记录（0 未用提示 / 1 概念 / 2 思路 / 3 伪代码）；
- 教师看板按 `mastery` 生成热力图；Planner 选「掌握度最低 + 最近未练」的知识点。

---

## 6. Agent 设计

### 6.1 三角色职责与契约

| 角色 | 触发 | 输入 | 输出 | 工具 | 约束 |
|---|---|---|---|---|---|
| **Tutor** | 学生在练习页提问 / 点「提示」 | 题面、学生代码/答案、上次判题结果、hint_level、检索片段 | SSE 文本 + `cite` 事件 + 可选 `artifact` | `search_knowledge`、`draw_diagram` | 苏格拉底：先问思路；不直接贴完整答案；每次只给一级提示；引用必须带讲义文件名 |
| **Grader** | `POST /api/edu/attempts` 判题后 | 题面、代码、失败用例、编译/运行错误、标准答案 | 结构化 JSON：`{verdict, error_class, evidence, fix_hint, kp_tags, confidence}` | 无（判题走 FunctionGraph，LLM 只做错因） | 错因只能从 6 类里选：概念混淆 / 边界条件 / 复杂度 / 语法 / 审题 / 数据结构选择；必须给「证据行」 |
| **Planner** | 练习页加载 / 提交后 / 主动点「学习计划」 | mastery 全表、最近 10 次 attempts、题库未完成列表 | 结构化 JSON：`{focus_kp, next_exercises[], review_plan, rationale}` | 无 | 先规则兜底（最低掌握度 + 未练题），LLM 只负责组织语言；不编造题库里没有的题号 |

### 6.2 编排流程

```
页面加载 /study
  → Planner 生成今日计划（规则 + LLM 组织）
  → 学生选练习 → 题面（GaussDB）→ Tutor 开场提问（SSE）
  → 学生提交 → FunctionGraph 判题 → Grader 错因（MaaS）
  → mastery 更新（GaussDB）→ Planner 刷新下一步
  → 教师看板（GaussDB 聚合）
```
三个角色共享同一个 `deck/edu/agents.py`，按 `role` 拼 system prompt；**不是三个独立服务**（12 天没必要时序图里画三个框就行）。

### 6.3 提示词要点

- **EDU_CORE_PROMPT（新增，替换 CORE_PROMPT）**：
  - 禁用表情包规则（基线要求每条回复 2~3 张，教育场景不需要）；
  - 不允许无关联网搜索；只允许 `search_knowledge` 查讲义；
  - 先判断学生卡在哪一步，再给一级提示；
  - 引用格式：`（出处：ds-tree.md §3.2）`；没有检索到就说没有；
  - 学生要完整答案时：先要求其复述思路；连续两次同一错误可直接讲评。
- **Grader 提示词**：只输出 JSON（schema 固定），禁止自由发挥；`evidence` 必须引用学生代码行号或判题输出；
- **Planner 提示词**：输入 JSON（掌握度/最近提交），输出 3 条以内行动，题号必须来自候选列表。

### 6.4 三个工具

| 工具 | 来源 | 输入 | 输出 | 华为云依赖 |
|---|---|---|---|---|
| `search_knowledge(query, top_k)` | 基线 `deck/tools/kb.py` | 关键词/问题 | 片段 + 文件名/页码 | 讲义来自 OBS；向量走 MaaS `bge-m3` |
| `judge_code(exercise_id, code)` | 新增 `deck/tools/judge.py` | 题号 + 学生代码 | 通过/失败用例、耗时、stderr | FunctionGraph |
| `draw_diagram(kind, data)` | 基线 `deck/tools/diagram.py` | 树/流程图数据 | SVG artifact | 产物上传 OBS（异步） |

`deck/tools/__init__.py` 新增 `edu` 工具组；`TOOL_GROUPS` 里挂上，后台可按组开关。
`judge_code` 加入 `UNTRUSTED_TOOLS`（判题输出含学生代码内容，进模型上下文前要包数据边界）。

### 6.5 安全与注入防护

- 讲义、学生代码、判题输出都视为不可信内容，沿用基线 `UNTRUSTED_TOOLS` 包装；
- 判题函数不接收任意 URL/文件路径，只接收 `exercise_id` + 代码字符串；
- 代码长度上限 20KB、用例数上限 20、单测 2s、总 20s、内存 256MB、无公网；
- 前端不返回隐藏用例，只返回失败用例的「第几个 + 期望/实际」脱敏信息（演示题可给样例）。

### 6.6 代码接入点（文件级）

```
deck/edu/__init__.py
deck/edu/api.py          # /api/edu/* 路由（挂在 deck/web/app.py 的 app 上）
deck/edu/store.py        # GaussDB 仓储（连接池、SQL、事务）
deck/edu/agents.py       # 三角色提示词与结构化输出解析
deck/edu/judge.py        # FunctionGraph 客户端 + 本地受限容器回退
deck/edu/mastery.py      # 掌握度更新
deck/edu/obs.py          # OBS SDK 封装（同步/上传/预签名）
deck/edu/health.py       # 华为云依赖健康检查（答辩加分）
deck/edu/prompts/{tutor,grader,planner}.md
deck/tools/judge.py      # judge_code 工具（Agent 可调）
deck/config.py           # + EDU_CORE_PROMPT、角色提示词路径
deck/core.py             # DeckAgent(..., edu_role="tutor") 支持
deck/web/app.py          # include_router(edu_router)、/study、/teacher 静态页
deck/web/static/{study.html,study.js,teacher.html,teacher.js,edu.css}
scripts/{seed_course.py,eval_20.py,smoke_huawei.py,check_secrets.py}
tests/test_edu_*.py
docs/design/{architecture.png,render_arch.py,reproduce.md,env-inventory.md}
```

---

## 7. 12 天任务拆解（2026-11-18 → 11-30）

### 7.1 分工

| 代号 | 角色 | 负责 |
|---|---|---|
| A | 学生 A（云/后端） | 华为云资源、MaaS/GaussDB/OBS/FunctionGraph、部署、后端接口 |
| B | 学生 B（前端/产品） | 三个页面、交互、演示脚本、视频 |
| C | 学生 C（算法/内容） | 讲义、20 题、测试用例、错因分类、评测 |
| T | 指导教师 | 报名、账号/预算、合规、答辩辅导 |
| AI | 编码代理（本工作区） | 脚手架/接口/页面实现、测试、脚本文档，人工审核 |

> 规则：每天 30 分钟站会；**每天结束时主流程必须能跑**；不追求功能多，追求演示稳。

### 7.2 每日计划

| 日期 | 负责人 | 任务 | 产出 | 验收（可执行） |
|---|---|---|---|---|
| **Day 0**<br>11-18 | T+A | 确认报名（3 学生+1 教师、同校、校内截止）；开通比赛华为云账号；MaaS 开通并拿到 Key（存 DEW）；预算告警；GaussDB 贵阳一可用性确认 | 账号/资源清单（无密钥）；报名回执 | 控制台能看到 MaaS 模型列表；`gaussdb` 可开通或确定回退 |
| **Day 1**<br>11-19 | A | VPC/子网/安全组/EIP/ECS；OBS 私有桶；FunctionGraph 函数骨架；ECS 装 Docker；部署基线镜像 | 可访问的 `http://<EIP>/api/ping`；桶/函数截图 | `curl /api/ping` 200；`docker ps` 正常；外网 HTTPS 可达 |
| **Day 2**<br>11-20 | A | 接 MaaS：改 `chat_base`/`model`/key；SSE 聊天跑通；10 并发冒烟；配 systemd + 日志文件 | 聊天可用；LTS 采集打通（可延后） | 页面发消息有流式回复；`/api/chat` 无 5xx；token 用量可查 |
| **Day 3**<br>11-21 | A+C | GaussDB 建 schema/表；数据层适配（GaussDB 连接器）；`seed_course.py` 导入 20 题；讲义上传 OBS 并同步到 `knowledge/`；bge-m3 向量索引 | 20 题入库；知识库可检索 | `SELECT count(*) FROM edu.exercises`=20；检索返回 3 条带文件名片段 |
| **Day 4**<br>11-22 | A+AI | 教育域 API 骨架（课程/大纲/题目/提交）；课程首页 `/study`；统一错误处理与鉴权 | 课程页可浏览 20 题；接口测试 | `pytest -q` 全绿（含基线）；页面能看到章节与进度 |
| **Day 5**<br>11-23 | A+C | FunctionGraph `judge_code`（Python 3.12）；6 道代码题隐藏用例；判题 API + `/api/edu/run`；预热策略 | 判题可用；错误分类初版 | 6 题正确代码全过；错误代码返回失败用例与耗时；p50 < 2s |
| **Day 6**<br>11-24 | A+AI | 三角色提示词与结构化输出；`/api/edu/chat` 角色路由；Tutor 三级提示；Grader 错因；Planner 计划；`cite` 事件 | 三角色可演示 | Tutor 不直接给答案；Grader 返回 6 类之一；Planner 计划题号都在题库 |
| **Day 7**<br>11-25 | B+AI | 练习工作台 `/study/practice/{id}`：代码编辑器、运行/提交、提示按钮、画图 tab、引用卡片、错因卡 | 端到端练习闭环 | 从课程页进入→提交→提示→画图→掌握度变化全通 |
| **Day 8**<br>11-26 | B+C | 教师看板 `/teacher`；学生学情页；8 名假学生 × 20 次提交 seed；聚合 SQL | 看板可演示 | 看板数字与 SQL 手算一致；热力图有层次 |
| **Day 9**<br>11-27 | C+AI | 20 题评测：baseline（MaaS 直答无工具）vs 本作品；指标脚本；Top3 问题修复 | 评测报告 JSON + 对比表 | 20×2 组结果齐全；指标表可引用到 PPT |
| **Day 10**<br>11-28 | A+B | LTS 日志检索、APM 链路、`/api/edu/health` 全绿；架构图定稿；3 分钟视频录制 | 华为云证据包 + 视频初版 | 日志能查到一次判题；链路能看到 Tutor 调用；健康检查 5 项 ok |
| **Day 11**<br>11-29 | 全员 | 安全合规检查（密钥扫描、子账号权限、沙箱、脱敏）；一键复现脚本；全流程彩排 2 次；材料打包 | 提交包 + 彩排记录 | `check_secrets.py` 0 命中；新环境 30 分钟复现；彩排零卡顿 |
| **Day 12**<br>11-30 | T+A | 提交（留 6 小时缓冲）；截图归档；资源降配/释放；复盘 | 提交回执 | 官网显示已提交；费用停止增长 |

### 7.3 关键依赖与降级顺序

```
Day1 环境 → Day2 MaaS → Day3 数据 → Day4 课程页 → Day5 判题 → Day6 三角色 → Day7 工作台 → Day8 看板 → Day9 评测
```
- 卡住时的砍功能顺序：`学生学情页 → 教师看板热力图（保表格）→ 画图 → Planner 计划 → 6 道代码题缩到 4 道`；
- **绝不砍**：MaaS 推理、GaussDB 数据、判题、20 题评测——这四个是赛题得分点。

---

## 8. MVP 页面清单

### 8.1 页面

| # | 路由 | 名称 | 核心元素 | 数据来源 | 优先级 | 负责人 |
|---|---|---|---|---|---|---|
| P0-1 | `/login` | 登录（复用） | 账号密码、验证码、演示账号提示 | SQLite | P0 | 基线 |
| P0-2 | `/study` | 课程首页（新） | 课程卡、章节进度、今日计划（Planner）、掌握度概览、继续学习按钮 | GaussDB + MaaS | P0 | B |
| P0-3 | `/study/practice/{id}` | 练习工作台（新） | 题干、选项卡、代码编辑器、运行/提交、三级提示按钮、Tutor 对话浮层、引用卡片、画图 tab、判题结果与错因卡、掌握度变化 | GaussDB + FunctionGraph + MaaS + OBS | P0 | B |
| P0-4 | `/teacher` | 教师看板（新） | 班级概览（人数/提交/通过率）、高频错题 Top5、知识点热力图、学生进度表、提交详情抽屉、华为云服务状态条 | GaussDB 聚合 | P0 | B |
| P1-1 | `/study/report` | 学生学情（新） | 本周提交、正确率趋势、薄弱知识点、Planner 建议 | GaussDB | P1 | B |
| P1-2 | `/admin/edu` | 题库管理（新） | 课程/章节/题目 CRUD、用例编辑（仅教师） | GaussDB | P1 | A |
| — | `/` | 自由问答（保留） | 原聊天页，导航降级；不参与演示 | SQLite | P2 | 基线 |

### 8.2 练习工作台线框（文字稿）

```
┌──────────────────────────────────────────────────────────┐
│ 数据结构 · 树与二叉树   第 13/20 题   掌握度 ▓▓▓░░ 62%   │
├───────────────────────────────┬──────────────────────────┤
│ 题面（Markdown/LaTeX）         │ Tutor 对话（SSE 流式）    │
│ 3.2 前序遍历：…                │ [Tutor] 先说说前序是哪种  │
│ 样例输入/输出                  │ 顺序？                    │
│                               │ [我] …                    │
│ ┌─ 代码编辑器 ──────────────┐  │ [Tutor] 提示 1/3：根节点… │
│ │ def preorder(root):       │  │ （出处：ds-tree.md §3.2）│
│ │     ...                   │  ├──────────────────────────┤
│ └───────────────────────────┘  │ [运行样例] [提交判题]     │
│ 判题结果：3/5 通过 · 错因：边界 │ [Tutor 提示 ▾] [画图]     │
└───────────────────────────────┴──────────────────────────┘
```

### 8.3 教师看板线框

```
班级：计科 2024-1（8 人）   课程：数据结构   周次：第 11 周
┌ 提交 126 · 通过率 61% · 平均用时 4.2min · 活跃 7/8 ┐
├ 高频错题 Top5（题号/错误率/主要错因）
├ 知识点热力图（学生 × 知识点，红→绿）
├ 学生进度表（姓名/完成/掌握度/最近活动）→ 点击看提交详情
└ 华为云服务：MaaS ok · GaussDB ok · OBS ok · FunctionGraph ok · LTS ok
```

### 8.4 3 分钟演示动线

1. 0:00 登录 → `/study` 课程页，讲「不是聊天机器人」；
2. 0:20 打开第 13 题，提交一段错误的前序遍历代码；
3. 0:40 判题失败 → Grader 错因卡（边界条件 + 证据行）；
4. 1:00 Tutor 追问思路 → 点提示 1/2/3，不直接给答案；引用讲义；
5. 1:40 画图：把错误代码的执行路径画成树/流程；
6. 2:00 改对 → 通过 → 掌握度 +Δ → Planner 推荐下一题；
7. 2:20 教师看板：高频错题与热力图；
8. 2:40 架构图 + 控制台（MaaS 调用、GaussDB 表、FunctionGraph 调用、LTS 日志）→ 结束。

---

## 9. MVP 接口清单

### 9.1 复用基线接口（不改协议）

| 方法 | 路径 | 用途 |
|---|---|---|
| POST | `/api/auth/login` / `logout` | 登录/登出（Cookie） |
| GET | `/api/auth/me` | 当前用户 |
| GET/POST/DELETE | `/api/sessions`、`/api/sessions/{id}` | 会话 CRUD |
| GET | `/api/sessions/{id}/messages` | 历史消息 |
| POST | `/api/chat` | SSE 聊天（教育域用扩展字段，见 9.3） |
| GET | `/api/chat/live`、`/live/stream` | 断线续传 |
| GET | `/api/artifact/{id}`、`/svg`、`/png` | 画图产物 |
| POST | `/api/uploads/file` | 上传（练习页暂不用） |
| `/api/admin/*` | 后台 | 模型/Key/工具开关/用量（教师账号） |

### 9.2 新增教育域接口

> 全部要求登录 Cookie；`teacher` 前缀要求 `users.is_admin=1`。统一返回 `{"ok":true, ...}` / 错误 `{"ok":false,"error":{"code","message"}}`。

| # | 方法 | 路径 | 说明 | 请求要点 | 响应要点 | 华为云 | P |
|---|---|---|---|---|---|---|---|
| 1 | GET | `/api/edu/courses` | 我的课程 + 进度 | — | `[{id,name,progress,mastery,chapter_count}]` | GaussDB | P0 |
| 2 | GET | `/api/edu/courses/{cid}/outline` | 章节 + 题目状态 | — | `{chapters:[{id,title,exercises:[{id,type,title,status}]}]}` | GaussDB | P0 |
| 3 | GET | `/api/edu/exercises/{eid}` | 题面 | — | `{id,type,stem,options,starter_code,kp_tags,source_ref,sample_tests,hint_levels}` | GaussDB | P0 |
| 4 | POST | `/api/edu/run` | 仅跑样例（不计分） | `{exercise_id, code}` | `{ok, stdout, stderr, verdict, elapsed_ms}` | FunctionGraph | P0 |
| 5 | POST | `/api/edu/attempts` | 提交判分 + 错因 + 掌握度 | `{exercise_id, answer?, code?, duration_ms}` | `{attempt_id, verdict, score, failed_cases, error_class, fix_hint, mastery_delta}` | FunctionGraph + MaaS + GaussDB | P0 |
| 6 | GET | `/api/edu/attempts/{aid}` | 提交详情 | — | `{attempt, judge, diagnosis}` | GaussDB | P0 |
| 7 | POST | `/api/edu/chat` | Tutor/Planner 对话（SSE） | `{session_id, message, role:"tutor"\|"planner", exercise_id?, attempt_id?, hint_level?}` | SSE 事件（content/thinking/tool_*/cite/artifact/done） | MaaS + OBS | P0 |
| 8 | POST | `/api/edu/hint` | 取下一级提示（非流式，快） | `{exercise_id, attempt_id?, level}` | `{hint, level, cites:[{doc,section,chunk}]}` | MaaS + OBS | P0 |
| 9 | GET | `/api/edu/me/profile` | 我的掌握度/最近提交 | — | `{mastery:[{kp,score}], recent:[...], stats}` | GaussDB | P0 |
| 10 | GET | `/api/edu/me/plan` | 今日计划（Planner） | — | `{focus_kp, next_exercises:[{id,title,reason}], review_plan, rationale}` | MaaS + GaussDB | P0 |
| 11 | GET | `/api/edu/teacher/classes` | 我教的班 | — | `[{id,name,student_count,course}]` | GaussDB | P0 |
| 12 | GET | `/api/edu/teacher/classes/{id}/overview` | 班级概览 | `?week=` | `{submissions,pass_rate,avg_minutes,active_students,top_wrong:[...]}` | GaussDB | P0 |
| 13 | GET | `/api/edu/teacher/classes/{id}/heatmap` | 学生×知识点热力图 | — | `{kps:[], students:[{id,name,cells:[...]}]}` | GaussDB | P0 |
| 14 | GET | `/api/edu/teacher/classes/{id}/students` | 学生进度 | — | `[{user_id,name,done,total,mastery,last_active}]` | GaussDB | P0 |
| 15 | GET | `/api/edu/teacher/exercises/{eid}/stats` | 单题统计 | — | `{attempts,pass_rate,error_class_dist,top_wrong_answers}` | GaussDB | P1 |
| 16 | POST | `/api/edu/teacher/exercises` | 建题（P1） | 题面/答案/用例 | `{id}` | GaussDB | P1 |
| 17 | PUT | `/api/edu/teacher/exercises/{eid}` | 改题（P1） | 同上 | `{ok}` | GaussDB | P1 |
| 18 | GET | `/api/edu/health` | 华为云依赖健康 | — | `{maas, gaussdb, obs, functiongraph, lts, apm, checked_at}` | 全部 | P0 |
| 19 | GET | `/api/edu/eval/report` | 20 题评测结果（管理员） | `?run=` | `{run_id, metrics, per_item:[...]}` | GaussDB/OBS | P1 |
| 20 | POST | `/api/edu/events` | 前端埋点批量上报（可选） | `{events:[...]}` | `{ok}` | GaussDB | P2 |

### 9.3 `/api/chat` 扩展（最小改动）

```jsonc
// 请求新增两个可选字段，老客户端不受影响
{
  "session_id": "…",
  "message": "…",
  "edu_role": "tutor",          // tutor | grader | planner；缺省 = 基线人设
  "edu_context": {              // 可选：题号/提交 id，服务端补题面
    "exercise_id": 13,
    "attempt_id": 88
  }
}
```

SSE 新增事件（向后兼容，前端不认就忽略）：

| 事件 | 载荷 | 用途 |
|---|---|---|
| `cite` | `{items:[{doc,section,chunk,score}]}` | 引用卡片 |
| `role` | `{role:"tutor"}` | 前端区分气泡样式 |
| `mastery` | `{kp, before, after}` | 掌握度动画 |

### 9.4 接口示例：提交判题

```jsonc
// POST /api/edu/attempts
{"exercise_id": 13, "code": "def preorder(root):\n    ...", "duration_ms": 63000}

// 200
{
  "ok": true,
  "attempt_id": 1024,
  "verdict": "fail",
  "score": 0.4,
  "failed_cases": 2,
  "error_class": "边界条件",              // 6 类之一
  "fix_hint": "空树时 root 为 None，你的代码先访问了 root.val",
  "evidence": "第 2 行 root.val（判题：case2 输入 [] 触发 TypeError）",
  "mastery_delta": {"kp": "二叉树遍历", "before": 0.55, "after": 0.44},
  "judge_ms": 380
}
```

---

## 10. 20 题评测

### 10.1 题库构成（章节：树与二叉树）

| 题号 | 题型 | 知识点 | 难度 | 判分方式 |
|---|---|---|---|---|
| 1–8 | 选择 | 性质/遍历/完全二叉树/BST/堆 | 1–2 | 标准答案 |
| 9–12 | 填空 | 节点数/序列/树高/复杂度 | 2 | 标准答案（去空格） |
| 13–18 | 编程 | 前序/中序迭代/层序/深度/BST 校验/路径和 | 2–3 | FunctionGraph 隐藏用例 |
| 19 | 综合 | 读代码找错 + 画执行流程 | 3 | 人工/AI 评分 + 画图产物 |
| 20 | 综合 | 用树建模（表达式/文件系统）并画图 | 3 | 人工评分 + 画图产物 |

- 讲义：自写 `knowledge/ds-tree/`（约 8k 字 + 图），**不使用受版权保护的教材原文**；
- 每题带 `source_ref`（讲义章节），用于验证引用准确率；
- 隐藏用例存 GaussDB `exercise_tests` + OBS 备份，前端只见样例。

### 10.2 评测协议

| 组 | 设置 | 说明 |
|---|---|---|
| Baseline | MaaS 同一模型，system prompt = 「你是计算机助教，直接回答」，**无工具、无题库、无讲义** | 代表「普通聊天机器人」 |
| System | 本作品：Tutor 提示 + 判题 + 讲义引用 | 实验组 |

流程：3 名学生（或 5 名志愿者）各自独立做 20 题；选择题/填空题记录首答与是否使用提示；代码题记录提交次数、是否通过；全程记录用时。同一批人隔天做另一组（拉丁方平衡），避免学习效应。

### 10.3 指标

| 指标 | 定义 | 目标 |
|---|---|---|
| 首答正确率 | 第一次作答正确 / 总题数 | 比 baseline 高 10pp+ |
| 引导后正确率 | 使用 ≤3 级提示后正确 / 总题数 | 比 baseline 高 15pp+ |
| 代码通过率 | 代码题首次提交通过 / 代码题数 | ≥ 60% |
| 平均解决时间 | 从打开到判定通过 | 比 baseline 低 20% |
| 错因判对率 | 人工抽检 20 条错因，与教师判断一致 | ≥ 75% |
| 引用准确率 | 抽检 20 条 `cite`，确实出自对应讲义章节 | ≥ 90% |
| 满意度 | 5 人 Likert 1–5 | ≥ 4.0 |

### 10.4 结果表模板（跑完填真实数字，不预先编）

| 指标 | Baseline | 本作品 | Δ |
|---|---|---|---|
| 首答正确率 | — | — | — |
| 引导后正确率 | — | — | — |
| 代码通过率 | — | — | — |
| 平均解决时间 | — | — | — |
| 错因判对率 | — | — | — |
| 引用准确率 | — | — | — |
| 满意度 | — | — | — |

### 10.5 脚本与产物

- `scripts/eval_20.py`：调 MaaS 直答与 `/api/edu/attempts`，自动跑选择/填空/代码题，输出 `eval/results/<run>.json`；
- `scripts/make_report.py`：生成 Markdown 对比表；
- 产物入 OBS `eval/` 前缀 + 仓库 `eval/results/`（无密钥）。

---

## 11. 公开演示与答辩要点（防「只是聊天机器人」质疑）

1. **架构图 + 控制台**：MaaS 模型服务/调用日志、GaussDB 表与聚合 SQL、OBS 对象、FunctionGraph 函数配置与调用监控、LTS 日志；
2. **一次对话的链路**：APM 上展示 浏览器 → FastAPI → MaaS → GaussDB → FunctionGraph 的耗时拆解；
3. **失败演示**：关掉 FunctionGraph（或断 MaaS）→ 页面明确降级提示，说明关键路径依赖真实存在；
4. **取舍说明**：聊天历史 SQLite vs 教育域 GaussDB；为什么不用 CCE；为什么 MVP 不用 GaussDB 向量；
5. **合规**：独立环境、密钥零入库、假数据、自写讲义。

---

## 12. 安全、合规与成本

### 12.1 硬性要求逐条对照

| 要求 | 落实 | 验收人 |
|---|---|---|
| 独立华为云环境 | 新账号/比赛项目、独立 VPC、`codementor-*` 命名；生产服务器/域名/账号/Key 一律不碰 | T |
| 无密钥入库 | `.env`、`admin.json` gitignore；DEW/环境文件；`check_secrets.py` 扫仓库；材料截图打码 | A |
| 华为云进关键路径 | §4.2 五条链路 + `/api/edu/health` 现场演示 | 全员 |
| 12 天 MVP | §0/§7 范围锁定，砍功能顺序已定 | T |

### 12.2 密钥管理清单

- 允许落盘的只有：ECS 上 `/etc/codementor/env`（600，root 读）、DEW 凭据名；
- 禁止：`.env` 提交、日志打印 Key、前端代码/接口返回 Key、PPT/视频出现 Key、聊天截图出现 Key；
- 轮换：比赛结束轮换/删除 MaaS Key 与 DB 口令；GitHub/Gitee 仓库保持私有；
- 提交流程：`scripts/check_secrets.py` 检查 `ghp_`、`AK/SK`、`password=`、IP 正则，命中即失败。

### 12.3 判题沙箱安全

- 无公网 VPC；只读文件系统（函数内 `/tmp` 可写）；
- 单测 2s、总 20s、内存 256MB、CPU 1 核、进程数限制；
- 代码 20KB 上限；禁止 `exercise_id` 之外的入参；
- 输出截断 64KB；错误信息脱敏（不暴露服务器路径/环境变量）；
- 不对外网开放函数入口（仅 ECS 通过 IAM 凭证调用）。

### 12.4 数据与版权

- 学生数据全部假名，演示账号 `student01`–`student08`；
- 讲义自写，题库自编；如引用公开资料，注明来源且不整段复制；
- 学习事件只留必要字段（题号、结果、耗时），不留聊天原文到 GaussDB。

### 12.5 成本控制

- 预算告警（300/500 元）；ECS 按需，演示结束可关机（数据盘保留）；
- MaaS 用多少算多少，评测脚本限制最大 token；
- GaussDB 试用到期前决定：迁移 RDS PG 或释放（截图归档）；
- 比赛结束统一降配/释放，避免持续计费。

---

## 13. 风险与对策

| 风险 | 概率 | 对策 |
|---|---|---|
| GaussDB 在贵阳一不可开通 / 驱动不通 | 中 | 同区 RDS for PostgreSQL 保底，schema 不变；Day 3 前决策 |
| MaaS Key 生效慢 / 限流 | 中 | Day 2 提前开通；请求重试 + 前端提示；备用模型名 |
| FunctionGraph 冷启动影响演示 | 中 | 页面加载时预热；判题按钮 loading；函数配置预留实例（若支持） |
| 判题超时/安全争议 | 中 | 限时限额 + 无公网；演示只用固定题库；答辩说明非生产 OJ |
| 12 天做不完 | 高 | 砍功能顺序明确；每天可演示；P1 全部可丢 |
| 评委质疑复用旧项目 | 中 | 新增教育域模型/Agent/页面/评测 + 华为云架构，提交差异说明 |
| 密钥/信息泄露 | 低 | 独立环境 + 扫描脚本 + 截图检查 |
| 校内截止早于 11-30 | 高 | Day 0 先确认报名，不等到最后 |

---

## 14. 待拍板的 3 件事

1. **课程与判题语言**：推荐《数据结构 · 树与二叉树》+ Python 判题（稳）；若坚持 C/C++，需 FunctionGraph 自定义镜像，+2 天风险。
2. **数据层**：GaussDB 开发者版优先，同区 RDS for PostgreSQL 保底——需要确认比赛账号能否开通 GaussDB 试用。
3. **范围**：是否接受「教师看板只做 1 个班 + 8 名假数据学生」，以及 P1（学情页/题库管理）默认不做。

确认后：写详细实施计划（writing-plans）→ Day 1 开始搭环境。

---

## 附录 A：事实与来源

- 赛题/赛制/截止：`/sdcard/Download/DSH-Go/华为ICT创新赛_赛题1_方案.md`（用户提供，以官网为准）
- 基线能力：`/sdcard/Download/DSH-Go/AgentDeck_工程交接.md` + 仓库代码核对
- 华为云：ModelArts Studio 文档 `support.huaweicloud.com/bestpractice-maas/`；模型清单 `support.huaweicloud.com/model-list-maas/`；GaussDB `huaweicloud.com/product/gaussdb.html`；FunctionGraph `support.huaweicloud.com/.../functiongraph_01_1828.html`；OBS `huaweicloud.com/product/obs.html`；LTS/APM `huaweicloud.com/product/lts.html`、`/apm.html`；CodeArts `huaweicloud.com/product/codearts.html`
- 具体 URL 见调研记录（2026-11-18）；不确认的条目标注「部分确认」，Day 1 控制台复核后回填 §4.6。

## 附录 B：复现命令（目标状态，Day 11 前完成）

```bash
git clone <私有仓库地址> codementor && cd codementor
cp .env.example .env        # 填 MaaS base_url/model、DEW 凭据名；不提交
docker compose up -d --build
curl -s http://127.0.0.1:8000/api/ping
python scripts/smoke_huawei.py   # MaaS/GaussDB/OBS/FunctionGraph 连通性
pytest -q
```

## 附录 C：仓库状态

- 私有仓库：`ggxj-php/codementor`（GitHub，private）+ Gitee 同名私有镜像
- 分支：`main` = 基线 `e4eb47d`；tag `baseline-e4eb47d`
- 远端：`origin` = 比赛仓库，`upstream` = 原 Agent-Deck（只读参考）
- 本文与架构图：`docs/design/`
