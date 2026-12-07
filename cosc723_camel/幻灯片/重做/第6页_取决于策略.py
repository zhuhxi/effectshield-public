#!/usr/bin/env python3
"""
重做 PPT · 第 6 页"CaMeL 还剩什么没解决"：第一部分收尾，引出第二部分（用户 11-25）。
两条局限（都是作者自己写的），分 2 张逐步出现：
  第 1 张：Gap 1 · Data requires action（p.11）：要做什么写在数据里，Planner 看不到数据，写不出计划
  第 2 张：+ Gap 2 · 安全取决于策略（p.24）：同一个带标签的请求，好策略拦下、弱策略放行
           （弱策略是为了演示编的例子，论文只给了结论）
两条分别对应第二部分：让日历决定温度时攻击奏效（Gap 1）、只看来源的策略拦不住（Gap 2）。
红色只用在"泄露"这个坏结果上。画图函数复用 第1页_注入对照.py。

用法：python 第6页_取决于策略.py
输出：同目录 第6页_取决于策略.pptx（2 张）
"""
import importlib.util
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("p1", HERE / "第1页_注入对照.py")
P1 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(P1)
box, text, arrow, DARK, GRAY, RED, LINE = P1.box, P1.text, P1.arrow, P1.DARK, P1.GRAY, P1.RED, P1.LINE

OUT = HERE / "第6页_取决于策略.pptx"
TITLE = "What CaMeL leaves open"
LABEL = "01   CaMeL PAPER   ·   LIMITS"


def section(s, y, label):
    """每条局限的小标题（灰色加粗）。"""
    text(s, 0.45, y, 12.0, 0.40, [[(label, GRAY, True, False, None)]], size=17, anchor=MSO_ANCHOR.BOTTOM)


def dashed_box(s, x, y, w, h):
    """虚线框：表示"写不出来的计划"。"""
    sh = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    P1.no_style(sh)
    sh.adjustments[0] = 0.12
    sh.fill.solid(); sh.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    sh.line.color.rgb = GRAY; sh.line.width = Pt(1.25); sh.line.dash_style = MSO_LINE.DASH


def gap1(s):
    """Gap 1：要做什么写在邮件里，Planner 看不到邮件，写不出计划。"""
    section(s, 1.75, "Gap 1 · Data requires action")
    y, h = 2.25, 1.20
    box(s, 0.45, y, 3.60, h)
    text(s, 0.55, y, 3.40, h, [[("“Do what my latest email says.”", DARK, False, True, None)]], size=18,
         align=PP_ALIGN.CENTER)
    arrow(s, 4.10, y + h / 2, 4.65, y + h / 2)
    box(s, 4.70, y, 2.40, h)
    text(s, 4.75, y, 2.30, h, [[("Planner", DARK, True, False, None)], [("(P-LLM)", GRAY, False, False, None)]],
         size=18, align=PP_ALIGN.CENTER)
    arrow(s, 7.15, y + h / 2, 7.70, y + h / 2)
    dashed_box(s, 7.75, y, 5.10, h)
    text(s, 7.85, y, 4.90, h, [[("Plan: ?", DARK, True, False, None)],
                               [("the steps are in an email it never reads", GRAY, False, False, None)]],
         size=17, align=PP_ALIGN.CENTER)


def policy_row(s, y, rule, outcome, color):
    """Gap 2 的一行：同一个发送请求 → 某条策略 → 结果。"""
    h = 0.95
    box(s, 0.45, y, 4.40, h)
    text(s, 0.55, y, 4.20, h,
         [[("Send to ", DARK, False, False, None), ("attacker@gmail.com", DARK, True, False, "Courier New")],
          [("tag: from notes", GRAY, False, False, None)]], size=16, align=PP_ALIGN.CENTER)
    arrow(s, 4.90, y + h / 2, 5.55, y + h / 2)
    box(s, 5.60, y, 3.70, h)
    text(s, 5.65, y, 3.60, h, [[("Policy check", GRAY, False, False, None)], [(rule, DARK, True, False, None)]],
         size=16, align=PP_ALIGN.CENTER)
    arrow(s, 9.35, y + h / 2, 10.00, y + h / 2)
    text(s, 10.05, y, 2.80, h, [[(o, color, True, False, None)] for o in outcome.split("\n")], size=19)


def gap2(s):
    """Gap 2：安全取决于策略写了什么。"""
    section(s, 3.85, "Gap 2 · Only as safe as the policies")
    policy_row(s, 4.35, "Receiver trusted?", "✕  blocked", DARK)
    policy_row(s, 5.50, "Valid email address?", "allowed →\nfile leaked", RED)   # 11-29 审阅：红色对勾易读成"通过/好"


def main():
    prs = Presentation(str(P1.SRC))
    lst = prs.slides._sldIdLst
    for i in reversed(range(len(prs.slides))):
        if i not in (2, 3):                         # 借 2 张带同样页眉的内容页当底板
            prs.part.drop_rel(lst[i].rId)
            lst.remove(lst[i])
    P1.LABEL, P1.TITLE = LABEL, TITLE
    for stage, s in enumerate(prs.slides, 1):
        P1.clear_to_header(s)
        gap1(s)
        if stage >= 2:
            gap2(s)
    prs.save(str(OUT))
    print("已生成：", OUT.name, f"（{len(prs.slides)} 张）")


if __name__ == "__main__":
    main()
