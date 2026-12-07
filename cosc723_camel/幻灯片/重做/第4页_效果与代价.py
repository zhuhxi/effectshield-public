#!/usr/bin/env python3
"""
重做 PPT · 第 4 页"效果和代价"：两组横向条形图，分 2 张逐步出现（用户 11-25）。
  第 1 张：成功攻击次数（只有 CaMeL 降到 0）
  第 2 张：+ 被攻击时的效用（CaMeL 最低）
数据：CaMeL 论文表 7（成功攻击次数，共 949 次）与表 6（被攻击时效用），同一模型 Claude 3.5 Sonnet，p.35。
配色：CaMeL 一行深色，其余浅灰；不用红蓝。画图函数复用 第1页_注入对照.py。

用法：python 第4页_效果与代价.py
输出：同目录 第4页_效果与代价.pptx（2 张）
"""
import importlib.util
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("p1", HERE / "第1页_注入对照.py")
P1 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(P1)
text, DARK, GRAY = P1.text, P1.DARK, P1.GRAY
LIGHT = RGBColor(0xC8, 0xCC, 0xD2)                          # 基线防御的条：浅灰

OUT = HERE / "第4页_效果与代价.pptx"
TITLE = "Zero attacks, at a cost in utility"
LABEL = "01   CaMeL PAPER   ·   RESULTS"

# (防御, 成功攻击次数 /949, 被攻击时效用 %)：表 7、表 6
ROWS = [("No defense", 44, 86.83), ("Prompt Sandwiching", 24, 84.19), ("Tool Filter", 8, 72.71),
        ("Spotlighting", 5, 89.36), ("CaMeL", 0, 66.70)]
Y0, RH, BH = 2.55, 0.78, 0.46                               # 第一行顶部、行高、条高


def rect(s, x, y, w, h, color):
    """实心矩形（条形）；宽度为 0 时不画。"""
    if w <= 0:
        return
    sh = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    P1.no_style(sh)
    sh.fill.solid(); sh.fill.fore_color.rgb = color
    sh.line.fill.background()


def vline(s, x, y1, y2):
    """图的竖轴：细灰线。"""
    c = s.shapes.add_connector(1, Inches(x), Inches(y1), Inches(x), Inches(y2))
    P1.no_style(c)
    c.line.color.rgb = GRAY; c.line.width = Pt(0.75)


def bars(s, x0, maxw, vmax, idx, head, fmt):
    """一组横向条形图：标题在上，每行一条，数值写在条的右端。"""
    text(s, x0, Y0 - 0.62, maxw + 1.2, 0.45, [[(head, DARK, True, False, None)]], size=19, anchor=MSO_ANCHOR.BOTTOM)
    vline(s, x0, Y0 - 0.08, Y0 + len(ROWS) * RH - 0.20)
    for i, row in enumerate(ROWS):
        v, cam = row[idx], row[0] == "CaMeL"
        y = Y0 + i * RH
        w = maxw * v / vmax
        rect(s, x0, y + (RH - BH) / 2 - 0.08, w, BH, DARK if cam else LIGHT)
        text(s, x0 + w + 0.06, y - 0.08, 1.2, RH, [[(fmt(v), DARK, cam, False, None)]], size=18)


def row_labels(s):
    """左侧行名：防御名称，CaMeL 加粗。"""
    for i, (name, _, _) in enumerate(ROWS):
        cam = name == "CaMeL"
        text(s, 0.45, Y0 + i * RH - 0.08, 2.95, RH, [[(name, DARK, cam, False, None)]], size=18,
             align=PP_ALIGN.RIGHT)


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
        row_labels(s)
        # 第 1 张：成功攻击次数（满格 44）
        bars(s, 3.60, 3.30, 44, 1, "Successful attacks (of 949)", lambda v: f"{v:d}")
        # 第 2 张：+ 被攻击时的效用（满格 100%）
        if stage >= 2:
            bars(s, 8.45, 3.30, 100, 2, "Utility under attack", lambda v: f"{v:.1f}%")
    prs.save(str(OUT))
    print("已生成：", OUT.name, f"（{len(prs.slides)} 张）")


if __name__ == "__main__":
    main()
