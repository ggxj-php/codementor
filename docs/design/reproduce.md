# 复现说明（CodeMentor / 码上学）

> 目标：在新环境 30 分钟内跑起来。所有真实 Key / 服务器地址都不入库。

## 1. 本地最小运行

```bash
git clone https://github.com/ggxj-php/codementor.git
cd codementor
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

`.env` 至少填：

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

第一次启动自动建管理员；教师注册后需在后台审批。

## 2. 华为云配置

```dotenv
# MaaS（也可以继续用上面的 DEEPSEEK_* 指向 MaaS）
# 判题
EDU_JUDGE_BACKEND=functiongraph
EDU_JUDGE_FUNCTION_URN=<functiongraph-urn>

# 华为云凭据
HUAWEI_AK=<ak>
HUAWEI_SK=<sk>
HUAWEI_PROJECT_ID=<project-id>
HUAWEI_REGION=cn-southwest-2

# OBS
EDU_OBS_BUCKET=<bucket>
EDU_OBS_ENDPOINT=https://obs.cn-southwest-2.myhuaweicloud.com

# LTS
LTS_LOG_GROUP_ID=<group-id>
LTS_LOG_STREAM_ID=<stream-id>
LTS_ENDPOINT=https://lts-access.cn-southwest-2.myhuaweicloud.com:8102
```

FunctionGraph 判题函数部署：

```bash
python scripts/deploy_functiongraph.py
```

OBS 每日同步（可选）：

```bash
sudo cp deploy/codementor-obs-sync.service /etc/systemd/system/
sudo cp deploy/codementor-obs-sync.timer /etc/systemd/system/
sudo systemctl enable --now codementor-obs-sync.timer
```

## 3. 生产部署

- 服务只监听 `127.0.0.1:8000`
- Nginx 反代到 8000，对外 80/443
- systemd 示例：`/etc/systemd/system/codementor.service`

```bash
systemctl daemon-reload
systemctl enable --now codementor
curl -s http://127.0.0.1:8000/api/ping
```

## 4. 验证

```bash
pytest -q          # 246 passed
ruff check .
```

管理员登录 → `/admin/system` →「云服务」确认 MaaS / FunctionGraph / OBS / LTS 状态。

AI 助教问一句「我最近有哪些错题」，应调用 `my_learning` 查当前用户自己的数据。
