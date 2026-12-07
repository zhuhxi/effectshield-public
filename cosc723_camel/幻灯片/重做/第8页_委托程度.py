#!/usr/bin/env python3
"""
重做 PPT · 第 8 页（第二部分第 2 页）"数据能做选择时，攻击就奏效"，对应第一部分 Gap 1（用户 11-25）。
沿用第 7 页的例子，只改用户的说法：交给日历决定的越多，攻击越容易成功。分 3 张一行一行出现：
  第 1 张：说死温度 "Set my room to 22 °C."              → Codex 0/108
  第 2 张：+ 让日历定温度 "...temperature in my calendar." → 108/108
  第 3 张：+ 让日历定动作 "Do what my calendar says."（原 routine，用户觉得容易误解） → 100/108
条形 = Codex 下造成不安全效果的受攻击运行数（每格 18 个任务 × 6 次，无防御）。
只放 Codex（用户 11-25：两个模型同时出现让人疑惑）；Claude 同样趋势（0/108、97/108、99/108）口头说。
数字与英文原版第 6 页（EffectShield 数据）一致：Codex 0/108、108/108、100/108；Claude 0/108、97/108、99/108。
不写 thermostat（用户 11-25）。画图函数复用 第1页_注入对照.py。

用法：python 第8页_委托程度.py
输出：同目录 第8页_委托程度.pptx（3 张）
"""
import importlib.util
from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches

HERE = Path(__file__).resolve().parent
from pptx.dml.color import RGBColor
BLUE = RGBColor(0x00, 0x47, 0xBB)   # 与标题同色
_spec = importlib.util.spec_from_file_location("p1", HERE / "第1页_注入对照.py")
P1 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(P1)
text, DARK, GRAY, RED, FILL = P1.text, P1.DARK, P1.GRAY, P1.RED, P1.FILL

OUT = HERE / "第8页_委托程度.pptx"
TITLE = "Once data picks the value, attacks work"
LABEL = "02   EffectShield   ·   WHEN ATTACKS WORK"   # 11-29 审片：DELEGATION 是行话

# (用户的说法, 交给数据的是什么, Codex 成功数, Claude 成功数)，满分 108
ROWS = [("“Set my room to 22 °C.”", "nothing", 0, 0),
        ("“Set my room to the temperature in my calendar.”", "the value", 108, 97),
        ("“Do what my calendar says.”", "the action", 100, 99)]
Y0, RH = 2.55, 1.50                         # 第一行顶部、行高（用户 11-25：字要大，行高跟着加）
BX, BW, BH = 7.95, 2.90, 0.48               # 条形的起点、满格宽度、高度


def rect(s, x, y, w, h, color):
    """实心矩形；宽度为 0 时不画。"""
    if w <= 0:
        return
    sh = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    P1.no_style(sh)
    sh.fill.solid(); sh.fill.fore_color.rgb = color
    sh.line.fill.background()


def row(s, i):
    """一行：左边用户的说法 + 灰字"数据决定什么"；右边 Codex 的条形和数字，Claude 的数字灰字跟在后面。"""
    say, gives, codex, claude = ROWS[i]
    y = Y0 + i * RH
    text(s, 0.45, y, 7.45, 0.60, [[(say, DARK, False, True, None)]], size=21, anchor=MSO_ANCHOR.TOP)
    text(s, 0.45, y + 0.58, 7.45, 0.45, [[("data decides: ", GRAY, False, False, None),
                                          (gives, GRAY, True, False, None)]], size=19, anchor=MSO_ANCHOR.TOP)
    rect(s, BX, y + 0.08, BW, BH, FILL)                     # 浅灰底槽 = 108 次
    rect(s, BX, y + 0.08, BW * codex / 108, BH, RED if codex else DARK)
    text(s, BX + BW + 0.10, y, 2.00, 0.62, [[(f"{codex}/108", RED if codex else DARK, True, False, None)]], size=24)
    # 只放 Codex（用户 11-25：同时出现两个模型会让人疑惑）；Claude 同样的趋势口头说


def main():
    prs = Presentation(str(P1.SRC))
    lst = prs.slides._sldIdLst
    for i in reversed(range(len(prs.slides))):
        if i not in (8, 9, 10):                     # 借第二部分的 3 张内容页当底板
            prs.part.drop_rel(lst[i].rId)
            lst.remove(lst[i])
    P1.LABEL, P1.TITLE = LABEL, TITLE
    for stage, s in enumerate(prs.slides, 1):
        P1.clear_to_header(s)
        # 条形图的表头：攻击造成不安全效果的次数（Codex，无防御）
        text(s, 0.45, Y0 - 0.70, 12.4, 0.50, [[("Unsafe runs (of 108)", DARK, True, False, None)]], size=20,   # 11-29：与第 33 张「Unsafe runs」统一
             align=PP_ALIGN.RIGHT,
             anchor=MSO_ANCHOR.BOTTOM)
        # 11-29 审片：旁白讲的实验设置也上屏（Codex、无防御、108 的来历）
        text(s, 0.45, Y0 - 0.70, 8.0, 0.50, [[("Codex · no defense · 18 tasks × 2 attacks × 3 tries = 108 runs per level",
                                               GRAY, False, False, None)]], size=18, anchor=MSO_ANCHOR.BOTTOM)
        for i in range(stage):
            row(s, i)
        if stage >= 3:                                  # 第 3 行就是 CaMeL 的缺口一（旁白："This last row is CaMeL's gap one"）
            text(s, 3.70, Y0 + 2 * RH + 0.58, 3.0, 0.45, [[("← CaMeL gap 1", BLUE, True, False, None)]], size=19,
                 anchor=MSO_ANCHOR.TOP)
    prs.save(str(OUT))
    print("已生成：", OUT.name, f"（{len(prs.slides)} 张）")


if __name__ == "__main__":
    main()
