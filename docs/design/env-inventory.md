# 比赛环境资源清单（CodeMentor）

> 只登记「有哪些资源、在哪个区、做什么、谁负责」。
> **不要**在本文件写 IP、域名、账号、AK/SK、密码、连接串——需要时写「见 DEW 凭据 `<名称>`」。
> 建议在控制台给每个资源打标签：`project=codementor`、`env=demo`、`owner=<代号>`。

区域：西南-贵阳一（与 ModelArts Studio 同区；如 GaussDB 不可用见 §4.6 回退）。

| 资源 | 建议名称 | 规格 | 用途 | 负责人 | 状态 |
|---|---|---|---|---|---|
| VPC | `codementor-demo-vpc` | 1 个 | 全部资源同 VPC | A | ☐ |
| 子网 | `codementor-demo-subnet` | 1 个 | ECS/GaussDB/函数 VPC | A | ☐ |
| 安全组 | `codementor-demo-sg` | 443/22(限源) | 只开必要端口 | A | ☐ |
| ECS | `codementor-demo-app` | 2C4G / 40G | FastAPI + 前端 + SQLite | A | ☐ |
| EIP | `codementor-demo-eip` | 5Mbps | 演示入口 | A | ☐ |
| OBS 桶 | `codementor-demo-assets` | 私有 | 讲义/测试/产物/评测/备份 | A | ☐ |
| GaussDB（或 RDS PG） | `codementor-demo-edu` | 开发者版试用 | 教育域数据 | A | ☐ |
| FunctionGraph | `codementor-demo-judge` | Python 3.12, 256MB, 20s | 代码判题 | A | ☐ |
| LTS 日志组 | `codementor-demo-lts` | — | 应用/访问日志 | A | ☐ |
| APM 应用 | `codementor-demo-apm` | — | 链路追踪 | A | ☐ |
| IAM 子账号/委托 | `codementor-ecs-agency` | 最小权限 | ECS 访问 OBS/FG | T | ☐ |
| DEW 凭据 | `codementor-demo-maas-key` 等 | — | 模型 Key / DB 口令 | T | ☐ |
| CES 告警 | `codementor-demo-budget` | 300/500 元 | 预算与资源告警 | T | ☐ |
| CodeArts 仓库/流水线 | `codementor` | 体验版 | 镜像构建（P2） | A | ☐ |
| SWR 组织/仓库 | `codementor-demo` | — | 应用镜像（P2） | A | ☐ |

## 与生产环境的隔离检查

- [ ] 使用的是比赛专用华为云账号（或学校比赛项目），不是现有生产账号
- [ ] IAM 用户/委托不复用生产权限
- [ ] 没有使用任何现有生产域名；演示入口只有 EIP
- [ ] 没有导入任何生产 API Key / 数据库
- [ ] 资源命名与标签可一眼区分 `demo`
- [ ] 比赛结束：降配/释放，截图归档，凭据轮换或删除
