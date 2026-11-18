# 复现说明（CodeMentor）

> 目标：评委/队友在**新的**环境里 30 分钟内跑起来。
> 本文件只写步骤和占位符；真实值由比赛环境提供，不入库。

## 1. 前置

- 已开通比赛专属华为云资源（见 `env-inventory.md`）
- ECS：Ubuntu 22.04+，Docker + Docker Compose
- 一个能访问 MaaS 的出口（ECS 有 EIP 或 NAT）
- 本地开发可用 Python 3.12（可选）

## 2. 拉代码

```bash
git clone <私有仓库地址> codementor
cd codementor
git checkout main        # 基线 tag: baseline-e4eb47d
```

## 3. 配置（不入库）

在 ECS 上：

```bash
sudo install -d -m 700 /etc/codementor
sudo install -m 600 /dev/null /etc/codementor/env
# 编辑 /etc/codementor/env（不要提交）：
#   TAFFY_ADMIN_NAME=teacher01
#   TAFFY_ADMIN_PASSWORD=<strong-password>
#   CHAT_BASE_URL=https://api.modelarts-maas.com/openai/v1
#   CHAT_MODEL=<控制台模型名>
#   MAAS_API_KEY=<从 DEW 取或由部署脚本注入>
#   GAUSSDB_DSN=<见 DEW 凭据名>
#   OBS_BUCKET=codementor-demo-assets
```

> 推荐：模型 Key / DB 口令存 DEW/CSMS；ECS 用委托换临时凭证，代码只读凭据名。
> 若时间紧，先用 600 权限的 env 文件，**绝不提交**。

## 4. 启动

```bash
docker compose up -d --build
curl -s http://127.0.0.1:8000/api/ping
```

浏览器访问 `http://<EIP>/login`（演示用 EIP，不使用生产域名）。

## 5. 数据初始化

```bash
python scripts/seed_course.py      # 20 题 + 8 名假学生 + 讲义索引
python scripts/make_kb_index.py    # 若基线索引器不自动跑
```

## 6. 华为云连通性

```bash
python scripts/smoke_huawei.py
# 期望：maas ok / gaussdb ok / obs ok / functiongraph ok / lts ok
```

## 7. 测试

```bash
pytest -q                 # 基线 192 + 新增教育域用例
ruff check .
```

## 8. 20 题评测

```bash
python scripts/eval_20.py --group baseline --out eval/results/baseline.json
python scripts/eval_20.py --group system   --out eval/results/system.json
python scripts/make_report.py eval/results/*.json > eval/results/report.md
```

## 9. 常见问题

| 现象 | 处理 |
|---|---|
| MaaS 401/403 | Key 是否生效、base_url 是否 OpenAI 兼容路径、模型名是否控制台一致 |
| GaussDB 连接失败 | 是否用 GaussDB/openGauss 连接器；安全组是否放行 VPC 内网；实例是否白名单 |
| FunctionGraph 超时 | 函数内存/超时配置；冷启动预热；判题用例是否过多 |
| 页面没有流式 | 反代是否关闭缓冲（`X-Accel-Buffering: no`）；SSE 是否被压缩 |
| 判题结果与本地不一致 | 函数运行时 Python 版本差异；随机/时间相关用例 |
