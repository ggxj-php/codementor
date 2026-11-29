# 定制与部署

## 1. 换模型

项目使用任意 OpenAI 兼容接口；比赛环境指向华为云 MaaS。

```dotenv
DEEPSEEK_API_KEY=<key>
DEEPSEEK_BASE_URL=https://api.modelarts-maas.com/openai/v1
DEEPSEEK_MODEL=<maas-model-name>
```

不认 `enable_thinking` 的接口可设置：

```dotenv
THINKING_PARAM=
```

## 2. 换课程 / 题库

- 教师后台 →「课程内容」新建课程、章节，再手动出题或 AI 批量出题
- 题型：单选、多选、填空、简答、编程
- 编程题支持样例测试 + 隐藏测试点；学生只能看样例
- 题库和章节保存在 `EDU_DB_PATH`（默认 `.cache/edu.db`）

## 3. 判题

```dotenv
# 本地开发
EDU_JUDGE_BACKEND=local

# 比赛环境：华为云 FunctionGraph
EDU_JUDGE_BACKEND=functiongraph
EDU_JUDGE_FUNCTION_URN=<urn>
```

函数代码在 `scripts/functiongraph_judge/`，部署：

```bash
python scripts/deploy_functiongraph.py
```

## 4. 讲义

讲义放在 `knowledge/`，AI 助教通过 `search_knowledge` 检索并在回答里标出处。

```bash
knowledge/
  ds-tree/
    lecture.md
```

后台「课程资料 → 课程讲义」可以查看/上传；索引由服务启动时重建。

## 5. 华为云

```dotenv
HUAWEI_AK=<ak>
HUAWEI_SK=<sk>
HUAWEI_PROJECT_ID=<project-id>
HUAWEI_REGION=cn-southwest-2

# OBS：讲义 / 产物 / 数据库备份
EDU_OBS_BUCKET=<bucket>
EDU_OBS_ENDPOINT=https://obs.cn-southwest-2.myhuaweicloud.com

# LTS：应用日志 + 访问日志
LTS_LOG_GROUP_ID=<group-id>
LTS_LOG_STREAM_ID=<stream-id>
LTS_ENDPOINT=https://lts-access.cn-southwest-2.myhuaweicloud.com:8102
```

建议 AK/SK 放 DEW/CSMS，ECS 通过委托或环境变量注入；仓库不保存真实凭据。

## 6. 修改界面

- 学生端：`deck/web/static/home.html`、`study.html`、`class.html`、`practice.html`
- 教师/管理后台：`deck/web/static/admin-v2.html`
- 公共样式：`deck/web/static/edu.css`
- AI 助教：`deck/web/static/assistant.html`、`assistant.css`

修改静态文件后不需要重启服务；浏览器会按 no-cache 重新取。修改后端需重启 `codementor`。

## 7. 部署

推荐：

```text
Nginx :80/:443 → 127.0.0.1:8000 FastAPI
                    ├─ SQLite（默认）
                    ├─ MaaS
                    ├─ FunctionGraph
                    ├─ OBS
                    └─ LTS
```

Docker 方式：

```bash
docker compose up -d --build
```

`docker-compose.yml` 只把 8000 绑到 `127.0.0.1`，对外由 Nginx 提供。
