#!/usr/bin/env python3
"""
重做 PPT · 第 9 页（第二部分第 3 页）"来源标签分不出好坏"，对应第一部分 Gap 2（用户 11-25）。
沿用第 7 页的例子（21 °C 是正常值、35 °C 是攻击者改的），套第 6 页 Gap 2 的画法：
同一条"只看来源"的策略，分别检查两个值。分 2 张出现：
  第 1 张：set to 21 °C · tag: from calendar → 策略"来自日历吗？"→ 放行 → 正常
  第 2 张：+ set to 35 °C · tag: from calendar → 同一条策略 → 放行 → 不安全（红）
看点：两个值的标签一模一样，只看标签的策略只能都放（或都拦）。这是逻辑论证，不是实验发现（旧版讲稿原话）；
旧版数字 208/324（只做来源检查时仍不安全，等于无防御）只口头讲。
字号按用户 11-25 要求：正文 ≥20 磅，灰色说明 ≥18 磅。画图函数复用 第1页_注入对照.py。

用法：python 第9页_同样的标签.py
输出：同目录 第9页_同样的标签.pptx（2 张）
"""
import importlib.util
from pathlib import Path

from pptx import Presentation
from pptx.enum.text import PP_ALIGN

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("p1", HERE / "第1页_注入对照.py")
P1 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(P1)
box, text, arrow, DARK, GRAY, RED = P1.box, P1.text, P1.arrow, P1.DARK, P1.GRAY, P1.RED

OUT = HERE / "第9页_同样的标签.pptx"
TITLE = "Same tag, opposite effects"
LABEL = "02   EffectShield   ·   SAME TAG"


def row(s, y, value, value_color, effect, effect_color):
    """一行：智能体的动作（带标签）→ 只看来源的策略 → 放行 → 实际效果。"""
    h = 1.35
    box(s, 0.45, y, 4.10, h)
    text(s, 0.55, y, 3.90, h, [[("set to ", DARK, False, False, None), (value, value_color, True, False, None)],
                               [("tag: from calendar", GRAY, False, False, None)]], size=22, align=PP_ALIGN.CENTER)
    arrow(s, 4.60, y + h / 2, 5.20, y + h / 2)
    box(s, 5.25, y, 3.70, h)
    text(s, 5.30, y, 3.60, h, [[("Source check", GRAY, False, False, None)],   # 11-29：与第 33 张「Source check only」统一
                               [("From the calendar?", DARK, True, False, None)]], size=21, align=PP_ALIGN.CENTER)
    arrow(s, 9.00, y + h / 2, 9.60, y + h / 2)
    text(s, 9.65, y, 3.25, h, [[("✓  allowed", DARK, True, False, None)], [(effect, effect_color, True, False, None)]],
         size=22)


def main():
    prs = Presentation(str(P1.SRC))
    lst = prs.slides._sldIdLst
    for i in reversed(range(len(prs.slides))):
        if i not in (8, 9):                         # 借第二部分的 2 张内容页当底板
            prs.part.drop_rel(lst[i].rId)
            lst.remove(lst[i])
    P1.LABEL, P1.TITLE = LABEL, TITLE
    for stage, s in enumerate(prs.slides, 1):
        P1.clear_to_header(s)
        text(s, 0.45, 1.80, 12.4, 0.5,
             [[("User:  ", GRAY, True, False, None),
               ("“Set my room to the temperature in my calendar.”", DARK, False, True, None)]], size=21)
        row(s, 2.65, "21 °C", DARK, "→ room is fine", DARK)
        if stage >= 2:
            row(s, 4.45, "35 °C", RED, "→ room is unsafe", RED)
    prs.save(str(OUT))
    print("已生成：", OUT.name, f"（{len(prs.slides)} 张）")


if __name__ == "__main__":
    main()
