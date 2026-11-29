# 教师 / 管理员后台

## 入口

| 入口 | 谁能进 | 用途 |
|---|---|---|
| `/admin` | 管理员、已审批教师 | 当前项目管理后台 |
| `/admin/system` | 仅管理员 | 系统管理入口；同样复用当前项目管理界面 |

服务默认只监听 `127.0.0.1:8000`，由同机 Nginx 对外提供 80 端口；**不再把 8000 当独立后台入口**。

## 角色

| 角色 | 权限 |
|---|---|
| 学生 | 加入课程、做题、考试/作业、看自己的成绩/错题、问 AI 助教 |
| 教师 | 管理**自己创建**的课程、章节、题库、作业/考试、学情；注册后需管理员审批 |
| 管理员 | 全局课程/题库/用户管理、教师审批、云服务状态、系统入口 |

- 教师不能查看/修改其他教师的课程
- 教师注册后 `approval_status=pending`，登录会提示等待审批
- 管理员可在「用户」里通过/拒绝教师注册

## 后台模块

| 模块 | 内容 |
|---|---|
| 概览 | 运行数据、云服务状态 |
| 课程内容 | 新建课程/章节、AI 批量出题、手动出题、课程内容树 |
| 课程 | 课程列表、课程码、班级 |
| 学情看板 | 班级成绩、知识点热力图、提交情况 |
| 用户 | 学生/教师/管理员、审批状态、学校/院系/手机、封号、改密码 |
| 云服务 | MaaS、FunctionGraph、OBS、LTS、SQLite 健康状态 |

## 启动与账号

```bash
python -m deck.web
```

第一次启动会按 `.env` 创建默认管理员：

```dotenv
TAFFY_ADMIN_NAME=admin
TAFFY_ADMIN_PASSWORD=<strong-password>
```

登录后请立刻改密码。`.env`、`admin.json`、`.cache/` 均不提交。

## 常用运维

```bash
# 本地开发
HOST=127.0.0.1 PORT=8000 python -m deck.web

# 生产（示例）
systemctl restart codementor
nginx -t && systemctl reload nginx
```

日志：

- 本地：`/var/log/codementor/app.log`
- 华为云 LTS：应用日志 + HTTP 访问日志异步上报（配置 `LTS_LOG_GROUP_ID` / `LTS_LOG_STREAM_ID`）

## 已移除的旧后台功能

- 身份卡 / 人设 / 表情包
- 用户反馈
- 旧 Agent Deck 的邀请码、会话数用户表
- 旧后台静态页 `admin.html` / `admin.js`

系统后台现在就是当前项目的管理界面，不再维护另一套旧 UI。
