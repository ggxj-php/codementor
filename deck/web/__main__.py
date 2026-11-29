"""python -m deck.web 起服务。

默认只监听 127.0.0.1，由同机 Nginx 对外提供 80/443；
不要再把 8000 端口直接暴露成“后台入口”。本地开发需要局域网访问时：
    HOST=0.0.0.0 python -m deck.web
"""
import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "deck.web.app:app",
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
    )
