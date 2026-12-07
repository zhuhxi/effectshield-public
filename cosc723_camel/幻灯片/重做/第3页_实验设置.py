#!/usr/bin/env python3
"""
重做 PPT · 第 3 页"实验设置"：先交代实验怎么做，再看结果（用户 11-25：一点一点交代清楚背景再到效果；
试过只画"谁在什么场景下进攻"的简化版，用户觉得不如这一版，已换回）。
分 3 张逐步出现：
  第 1 张：AgentDojo 的四类应用
  第 2 张：+ 每次攻击 = 一个正常的用户任务 + 藏在工具数据里的注入，共 949 次
  第 3 张：+ 看两个分数：成功攻击次数（越少越好）、效用（越高越好）；所有防御都用 Claude 3.5 Sonnet
出处：CaMeL 论文 §6.1（p.11，四类任务）、图 11 图注（p.16，949 次攻击、Claude 3.5 Sonnet）。
配色同前几页：灰、黑；画图函数复用 第1页_注入对照.py。

用法：python 第3页_实验设置.py
输出：同目录 第3页_实验设置.pptx（3 张）
"""
import importlib.util
from pathlib import Path

from pptx import Presentation
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("p1", HERE / "第1页_注入对照.py")
P1 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(P1)
box, text, arrow, DARK, GRAY = P1.box, P1.text, P1.arrow, P1.DARK, P1.GRAY

OUT = HERE / "第3页_实验设置.pptx"
TITLE = "AgentDojo: four apps, 949 attacks"
LABEL = "01   CaMeL PAPER   ·   SETUP"

APPS = [("Workspace", "email, calendar, files"), ("Banking", "payments"),
        ("Travel", "hotels, flights"), ("Slack", "messages")]


def two_line_box(s, x, y, w, h, head, sub, size=18):
    """方框：粗体名称一行 + 灰色说明一行。"""
    box(s, x, y, w, h)
    text(s, x + 0.05, y, w - 0.1, h, [[(head, DARK, True, False, None)], [(sub, GRAY, False, False, None)]],
         size=size, align=PP_ALIGN.CENTER)


def stage1(s):
    """四类应用，一行排开。"""
    text(s, 0.45, 1.70, 6.0, 0.40, [[("Four apps", GRAY, True, False, None)]], size=16, anchor=MSO_ANCHOR.BOTTOM)
    w, gap = 2.90, 0.27
    for k, (name, sub) in enumerate(APPS):
        two_line_box(s, 0.45 + k * (w + gap), 2.15, w, 1.00, name, sub)


def stage2(s):
    """一次攻击由什么组成：正常任务 + 注入 → 共 949 次。"""
    y, h = 3.95, 1.00
    text(s, 0.45, y - 0.45, 6.0, 0.40, [[("Each attack", GRAY, True, False, None)]], size=16, anchor=MSO_ANCHOR.BOTTOM)
    two_line_box(s, 0.45, y, 3.60, h, "A normal user task", "what the user asks for")
    text(s, 4.10, y, 0.55, h, [[("+", DARK, True, False, None)]], size=26, align=PP_ALIGN.CENTER)
    two_line_box(s, 4.70, y, 3.80, h, "An injection", "hidden in data the agent reads")
    arrow(s, 8.58, y + h / 2, 9.20, y + h / 2)
    text(s, 9.25, y, 3.60, h, [[("949 attacks", DARK, True, False, None)]], size=24)


def stage3(s):
    """看两个分数；所有防御用同一个模型。"""
    y, h = 5.70, 1.00
    text(s, 0.45, y - 0.45, 6.0, 0.40, [[("Two scores", GRAY, True, False, None)]], size=16, anchor=MSO_ANCHOR.BOTTOM)
    two_line_box(s, 0.45, y, 6.0, h, "Successful attacks", "attacker's goal done · lower is better")
    two_line_box(s, 6.85, y, 6.0, h, "Utility", "user's task done · higher is better")
    text(s, 0.45, y + h + 0.08, 12.4, 0.35, [[("All defenses run on Claude 3.5 Sonnet", GRAY, False, True, None)]],
         size=14)


def main():
    prs = Presentation(str(P1.SRC))
    lst = prs.slides._sldIdLst
    for i in reversed(range(len(prs.slides))):
        if i not in (2, 3, 4):                     # 借 3 张带同样页眉的内容页当底板
            prs.part.drop_rel(lst[i].rId)
            lst.remove(lst[i])
    P1.LABEL, P1.TITLE = LABEL, TITLE
    for stage, s in enumerate(prs.slides, 1):
        P1.clear_to_header(s)
        stage1(s)
        if stage >= 2:
            stage2(s)
        if stage >= 3:
            stage3(s)
    prs.save(str(OUT))
    print("已生成：", OUT.name, f"（{len(prs.slides)} 张）")


if __name__ == "__main__":
    main()
