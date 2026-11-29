# 部署与配置

## 1. 本地开发

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m deck.web
```

访问 `http://127.0.0.1:8000/login`。默认只监听 127.0.0.1；需要局域网调试时：

```bash
HOST=0.0.0.0 python -m deck.web
```

## 2. 必需配置

```dotenv
DEEPSEEK_API_KEY=<key>
DEEPSEEK_BASE_URL=https://api.modelarts-maas.com/openai/v1
DEEPSEEK_MODEL=<model-name>
TAFFY_ADMIN_NAME=admin
TAFFY_ADMIN_PASSWORD=<strong-password>
```

## 3. 华为云配置

```dotenv
# 判题：local / functiongraph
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

凭据建议放 DEW/CSMS；仓库不保存真实 AK/SK。

## 4. FunctionGraph

```bash
python scripts/deploy_functiongraph.py
```

函数入口：`scripts/functiongraph_judge/index.py`。  
判题接口返回逐测试点结果；学生只能看到样例，隐藏测试点只在教师端读取。

## 5. OBS 同步

```bash
python scripts/obs_sync.py
```

同步讲义、架构图、评测报告、SQLite 备份。定时任务示例：

```bash
sudo cp deploy/codementor-obs-sync.service /etc/systemd/system/
sudo cp deploy/codementor-obs-sync.timer /etc/systemd/system/
sudo systemctl enable --now codementor-obs-sync.timer
```

## 6. LTS 日志

应用日志和 HTTP 访问日志通过 `deck/edu/lts_log.py` 上报。  
未配置时只写本地 `/var/log/codementor/app.log`。

首次接入建议：

1. 在华为云 LTS 创建日志组/日志流
2. 把 `LTS_LOG_GROUP_ID` / `LTS_LOG_STREAM_ID` 写入 600 权限的环境文件
3. 重启服务，在后台「云服务」查看 LTS 状态

## 7. 生产部署

```text
Nginx 80/443 → 127.0.0.1:8000 → FastAPI
```

systemd 示例：

```ini
[Unit]
Description=CodeMentor
After=network-online.target

[Service]
User=codementor
WorkingDirectory=/opt/codementor
EnvironmentFile=/etc/codementor/env
ExecStart=/opt/codementor/.venv/bin/python -m deck.web
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
systemctl daemon-reload
systemctl enable --now codementor
curl -s http://127.0.0.1:8000/api/ping
```

Docker：

```bash
docker compose up -d --build
```

`docker-compose.yml` 只绑定 `127.0.0.1:8000`。

## 8. 验证

```bash
pytest -q
ruff check .
```

管理员登录 `/admin` →「云服务」，确认 MaaS / FunctionGraph / OBS / LTS 状态。
