"""教育域：课程、题库、判题、三角色 Agent、教师看板。

设计原则：
- 与基线解耦：不改 `deck/store.py`（聊天会话），教育域单独一个 SQLite/GaussDB 库；
- 云端可替换：存储与判题都留 backend 开关，本地开发用 SQLite + 受限子进程，
  比赛环境切 GaussDB + FunctionGraph；
- 零密钥：连接串、Key 一律来自环境变量，不写进任何文件。
"""
