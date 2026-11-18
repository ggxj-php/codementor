#!/usr/bin/env python3
"""生成 CodeMentor 华为云架构图（PNG）。

用法：python3 docs/design/render_arch.py
输出：docs/design/architecture.png（2x 分辨率，可直接放进 PPT / 设计文档）

不依赖 graphviz；用 Pillow 画，尺寸和文字位置完全可控，方便随时改文案。
"""
import os

from PIL import Image, ImageDraw, ImageFont

S = 2                      # 超采样倍数
W, H = 1300, 1010
FONT = "/system/fonts/NotoSansCJK-Regular.ttc"
IDX = 2                    # 0=JP 1=KR 2=SC 3=TC（按机器实测调整）
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "architecture.png")

C = {
    "ink": "#1F2A37", "sub": "#5B6B7A", "line": "#8A97A6",
    "blue": "#3E6FD8", "blue_bg": "#EAF1FB",
    "red": "#C8443F", "red_bg": "#FFEDEE",
    "green": "#2C8C55", "green_bg": "#E9F7EF",
    "purple": "#6A4FC8", "purple_bg": "#F0ECFF",
    "amber": "#B47210", "amber_bg": "#FFF4E0",
    "gray_bg": "#F4F6F8", "gray": "#6B7785",
    "white": "#FFFFFF",
}


def font(size):
    return ImageFont.truetype(FONT, size * S, index=IDX)


def tw(d, text, f):
    b = d.textbbox((0, 0), text, font=f)
    return b[2] - b[0]


def para(d, cx, cy, lines, f_title, f_body, title_color, body_color, gap=1.35):
    """在 (cx, cy) 居中画多行：第一行标题，其余正文。"""
    hs = []
    for i, line in enumerate(lines):
        f = f_title if i == 0 else f_body
        b = d.textbbox((0, 0), line, font=f)
        hs.append(b[3] - b[1])
        hs.append(int(f.size * (gap - 1)))
    total = sum(hs)
    y = cy - total // 2
    for i, line in enumerate(lines):
        f = f_title if i == 0 else f_body
        b = d.textbbox((0, 0), line, font=f)
        d.text((cx - (b[2] - b[0]) // 2, y - b[1]), line, font=f,
               fill=title_color if i == 0 else body_color)
        y += (b[3] - b[1]) + int(f.size * (gap - 1))


def box(d, x, y, w, h, lines, fill, outline, radius=12, width=3,
        title_color=None, body_color=None):
    d.rounded_rectangle([x * S, y * S, (x + w) * S, (y + h) * S], radius=radius * S,
                        fill=fill, outline=outline, width=width * S)
    para(d, (x + w / 2) * S, (y + h / 2) * S, lines,
         font(16), font(12), title_color or C["ink"], body_color or C["sub"])


def dashed_line(d, pts, color, width=2, dash=10, gap=7):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        x1, y1, x2, y2 = x1 * S, y1 * S, x2 * S, y2 * S
        dist = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        if not dist:
            continue
        ux, uy = (x2 - x1) / dist, (y2 - y1) / dist
        pos = 0
        while pos < dist:
            end = min(pos + dash * S, dist)
            d.line([(x1 + ux * pos, y1 + uy * pos), (x1 + ux * end, y1 + uy * end)],
                   fill=color, width=width * S)
            pos += (dash + gap) * S


def arrow(d, pts, color, label="", dashed=False, width=2, label_pos=0.5):
    if dashed:
        dashed_line(d, pts, color, width)
    else:
        d.line([(x * S, y * S) for x, y in pts], fill=color, width=width * S, joint="curve")
    (x1, y1), (x2, y2) = pts[-2], pts[-1]
    dist = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 or 1
    ux, uy = (x2 - x1) / dist, (y2 - y1) / dist
    L, Wd = 11, 6
    tip = (x2 * S, y2 * S)
    base = (x2 * S - ux * L * S, y2 * S - uy * L * S)
    nx, ny = -uy, ux
    d.polygon([tip, (base[0] + nx * Wd * S, base[1] + ny * Wd * S),
               (base[0] - nx * Wd * S, base[1] - ny * Wd * S)], fill=color)
    if label:
        seg = pts[max(0, int(len(pts) * label_pos) - 1):int(len(pts) * label_pos) + 1]
        if len(seg) < 2:
            seg = pts[-2:]
        mx = (seg[0][0] + seg[1][0]) / 2
        my = (seg[0][1] + seg[1][1]) / 2
        f = font(11)
        b = d.textbbox((0, 0), label, font=f)
        w, h = b[2] - b[0], b[3] - b[1]
        d.rectangle([(mx * S - w / 2 - 4 * S, my * S - h / 2 - 3 * S),
                     (mx * S + w / 2 + 4 * S, my * S + h / 2 + 3 * S)], fill=C["white"])
        d.text((mx * S - w / 2, my * S - h / 2 - b[1]), label, font=f, fill=color)


def vtext(d, im, x, y, text, f, fill):
    b = d.textbbox((0, 0), text, font=f)
    w, h = b[2] - b[0], b[3] - b[1]
    tmp = Image.new("RGBA", (w + 6, h + 6), (255, 255, 255, 0))
    td = ImageDraw.Draw(tmp)
    td.text((3 - b[0], 3 - b[1]), text, font=f, fill=fill)
    tmp = tmp.rotate(90, expand=True)
    im.paste(tmp, (x * S, y * S), tmp)


def main():
    im = Image.new("RGB", (W * S, H * S), C["white"])
    d = ImageDraw.Draw(im)

    # 标题
    d.text((60 * S, 26 * S), "CodeMentor 学习 Agent · 华为云架构（华为 ICT 2026-2027 · 赛题 1）",
           font=font(24), fill=C["ink"])
    d.text((60 * S, 60 * S),
           "关键路径上都是华为云产品：推理(ModelArts Studio) · 教育数据(GaussDB) · 资料/产物(OBS) · 判题(FunctionGraph) · 观测(LTS/APM)",
           font=font(12), fill=C["sub"])

    # 用户层
    box(d, 470, 92, 360, 54, ["学生 / 教师浏览器", "Web · 原生 JS + SSE 流式"],
        C["blue_bg"], C["blue"])

    # 接入层
    arrow(d, [(650, 146), (650, 176)], C["blue"], "HTTPS")
    box(d, 200, 176, 900, 48, ["EIP 公网 IP + 安全组（443）· WAF/ELB 为 P2 可选",
                               "仅 HTTPS；按源 IP 限流；不暴露数据库与函数入口"],
        C["gray_bg"], C["gray"])

    # 应用层
    d.rounded_rectangle([70 * S, 244 * S, 1230 * S, 574 * S], radius=16 * S,
                        fill="#F8FBFF", outline=C["blue"], width=2 * S)
    d.text((92 * S, 256 * S), "应用层 · ECS 西南-贵阳一（Docker Compose，非 root，2C4G 起步）",
           font=font(13), fill=C["blue"])
    arrow(d, [(650, 224), (650, 244)], C["blue"], ":443 → :8000")

    box(d, 92, 286, 330, 116,
        ["FastAPI 接入层（复用 deck.web）", "登录 / 会话 / SSE / 上传 / 产物",
         "断线续传 · 同一会话串行"],
        C["blue_bg"], C["blue"])
    box(d, 452, 286, 400, 116,
        ["教育域 API + Agent 编排（新增）", "课程 / 题库 / 判题 / 掌握度 / 看板",
         "Tutor（苏格拉底）· Grader（错因）· Planner（路径）"],
        C["red_bg"], C["red"])
    box(d, 882, 286, 320, 116,
        ["工具网关 + 静态前端", "知识库检索 / judge_code / 画图",
         "课程页 / 练习工作台 / 教师看板"],
        C["purple_bg"], C["purple"])
    box(d, 92, 430, 330, 60,
        ["SQLite 本地卷（会话历史）", "每日备份到 OBS；教育域数据不在此"],
        C["amber_bg"], C["amber"], radius=10)
    arrow(d, [(257, 402), (257, 430)], C["amber"], dashed=True)

    # 依赖层
    dep_y, dep_h = 646, 118
    box(d, 66, dep_y, 282, dep_h,
        ["ModelArts Studio（贵阳一）", "openPangu / DeepSeek / bge-m3",
         "OpenAI 兼容 API · 按 token 计费"],
        C["red_bg"], C["red"])
    box(d, 368, dep_y, 282, dep_h,
        ["GaussDB 开发者版", "课程 / 题库 / 隐藏测试 / 学习事件 / 掌握度",
         "备选：同区 RDS for PostgreSQL"],
        C["green_bg"], C["green"])
    box(d, 670, dep_y, 282, dep_h,
        ["OBS 私有桶", "教材讲义 / 隐藏测试 / 画图产物",
         "评测报告 / 数据库备份"],
        C["green_bg"], C["green"])
    box(d, 972, dep_y, 262, dep_h,
        ["FunctionGraph judge_code", "Python 3.12 · 无公网 VPC",
         "单测 2s / 256MB · 结果落库"],
        C["purple_bg"], C["purple"])

    arrow(d, [(492, 402), (492, 620), (207, 620), (207, dep_y)], C["red"],
          "推理 / 向量化", label_pos=0.5)
    arrow(d, [(652, 402), (652, 620), (509, 620), (509, dep_y)], C["green"],
          "SQL over TLS", label_pos=0.35)
    arrow(d, [(1030, 402), (1030, 620), (811, 620), (811, dep_y)], C["green"],
          "SDK · 教材 / 产物", label_pos=0.35)
    arrow(d, [(1112, 402), (1112, 620), (1103, 620), (1103, dep_y)], C["purple"],
          "调用判题", label_pos=0.35)

    # 运维与安全
    bar_y = 826
    dashed_line(d, [(1230, 470), (1262, 470), (1262, bar_y + 40), (1230, bar_y + 40)],
                C["gray"], width=2)
    vtext(d, im, 1246, 600, "日志 / Trace / 凭证 / 部署", font(10), C["gray"])
    d.rounded_rectangle([70 * S, bar_y * S, 1230 * S, (bar_y + 92) * S], radius=14 * S,
                        fill=C["white"], outline=C["gray"], width=2 * S)
    d.text((92 * S, (bar_y + 12) * S), "运维与安全（比赛证据链）", font=font(13), fill=C["gray"])
    chips = [
        ("LTS 日志", "ICAgent 采集应用/访问日志"),
        ("APM 链路", "OTel 上报 Tutor 链路"),
        ("CES 告警", "ECS / 函数 / DB 指标"),
        ("IAM + DEW", "子账号 + 委托 + 凭据管理"),
        ("CodeArts → SWR", "构建镜像、部署 ECS"),
    ]
    x = 90
    for title, sub in chips:
        w = 214
        d.rounded_rectangle([x * S, (bar_y + 38) * S, (x + w) * S, (bar_y + 86) * S],
                            radius=8 * S, fill=C["gray_bg"], outline=C["gray"], width=2 * S)
        f1, f2 = font(12), font(9)
        b1 = d.textbbox((0, 0), title, font=f1)
        d.text((x * S + (w * S - (b1[2] - b1[0])) / 2, (bar_y + 44) * S), title,
               font=f1, fill=C["ink"])
        b2 = d.textbbox((0, 0), sub, font=f2)
        d.text((x * S + (w * S - (b2[2] - b2[0])) / 2, (bar_y + 66) * S), sub,
               font=f2, fill=C["gray"])
        x += 228

    # 页脚
    d.text((60 * S, 952 * S),
           "约束：密钥/口令只放 DEW 或 ECS 环境（600），仓库与文档零密钥；学生数据脱敏；判题函数无公网、限时限额。",
           font=font(11), fill=C["sub"])
    d.text((60 * S, 974 * S),
           "实测事实（2026-11）：ModelArts Studio 仅西南-贵阳一，故全部资源同区；GaussDB 以开发者版免费试用为先，驱动需用 GaussDB/openGauss 连接器，psycopg2 不保证可用。",
           font=font(10), fill=C["gray"])

    im.resize((W, H), Image.LANCZOS).save(OUT, optimize=True)
    print("saved", OUT)


if __name__ == "__main__":
    main()
