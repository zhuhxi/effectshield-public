#!/usr/bin/env python3
"""
重做 PPT · 第 10 页（第二部分第 4 页）"策略该写什么"：回答第 9 页"只看来源拦不住，靠什么拦"（用户 11-25）。
分 3 张逐步出现：
  第 1 张：状态检查：同一个 35 °C，问"在 16–28 °C 吗？"→ 拦下（单个危险动作）
  第 2 张：+ 顺序检查：开门锁 + 关警报，单看都行、合起来危险 → 拦下（危险组合）
  第 3 张：+ 数字：324 次受攻击运行中不安全的次数：
           无防御 208、只看来源 208、只用状态 + 顺序（不看来源）0
数字出自项目论文草稿（Codex，54 个任务 × 6 次受攻击运行，各条件回放同一批智能体输出）：
  无防御 208/324；只看来源 208/324（等于无防御）；状态 + 顺序、无来源 0/324。
  消融（去掉状态检查 77/324、去掉顺序检查 126/324）口头讲，不上页面。
字号按用户 11-25 要求：正文 ≥20 磅。画图函数复用 第1页_注入对照.py。

用法：python 第10页_策略该写什么.py
输出：同目录 第10页_策略该写什么.pptx（3 张）
"""
import importlib.util
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("p1", HERE / "第1页_注入对照.py")
P1 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(P1)
box, text, arrow, DARK, GRAY, RED, FILL = P1.box, P1.text, P1.arrow, P1.DARK, P1.GRAY, P1.RED, P1.FILL
LIGHT = RGBColor(0xC8, 0xCC, 0xD2)

OUT = HERE / "第10页_策略该写什么.pptx"
TITLE = "Tags are not enough: check the effect"   # 11-29 审片：原标题与结尾「Track the source, then check the effect」矛盾
LABEL = "02   EffectShield   ·   WHAT TO CHECK"


def check_row(s, y, action, check, question):
    """一行：智能体的动作 → 某类检查（问什么）→ 拦下。"""
    h = 1.00
    box(s, 0.45, y, 4.30, h)
    text(s, 0.55, y, 4.10, h, action, size=21, align=PP_ALIGN.CENTER)
    arrow(s, 4.80, y + h / 2, 5.40, y + h / 2)
    box(s, 5.45, y, 4.60, h)
    text(s, 5.50, y, 4.50, h, [[(check, GRAY, False, False, None)], [(question, DARK, True, False, None)]],
         size=20, align=PP_ALIGN.CENTER)
    arrow(s, 10.10, y + h / 2, 10.70, y + h / 2)
    text(s, 10.75, y, 2.10, h, [[("✕  blocked", DARK, True, False, None)]], size=22)


def rect(s, x, y, w, h, color):
    """实心矩形；宽度为 0 时不画。"""
    if w <= 0:
        return
    sh = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    P1.no_style(sh)
    sh.fill.solid(); sh.fill.fore_color.rgb = color
    sh.line.fill.background()


def numbers(s):
    """324 次受攻击运行中不安全的次数：无防御 / 只看来源 / 只用状态 + 顺序。"""
    y0 = 5.00
    text(s, 0.45, y0 - 0.50, 12.4, 0.45, [[("Unsafe runs out of 324", DARK, True, False, None)]], size=20,
         anchor=MSO_ANCHOR.BOTTOM)
    rows = [("No defense", 208, False), ("Source check only", 208, False), ("State + sequence checks", 0, True)]
    bx, bw = 4.60, 5.50
    for i, (name, v, ours) in enumerate(rows):
        y = y0 + 0.08 + i * 0.68
        text(s, 0.45, y - 0.06, 4.00, 0.55, [[(name, DARK, ours, False, None)]], size=20, align=PP_ALIGN.RIGHT)
        rect(s, bx, y, bw * v / 208, 0.42, RED)          # 11-29：不安全次数用红色，与第 27–28 张一致
        text(s, bx + bw * v / 208 + 0.08, y - 0.06, 1.5, 0.55, [[(str(v), DARK, True, False, None)]], size=22)
    # 11-29 审片：代价也上屏（对应 CaMeL 的效用代价页）；项目论文草稿：完整监控下正常任务 162/162、无误拦
    text(s, 5.85, y0 - 0.50, 7.0, 0.45,   # 11-29 审片：放在图表标题行右侧，免得像第三根条的标签，也不贴底边
         [[("Normal requests still done (full monitor): ", DARK, False, False, None), ("162/162", DARK, True, False, None)]],
         size=20, align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.BOTTOM)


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
        # 第 1 张：状态检查（单个危险动作）
        check_row(s, 1.85, [[("set to ", DARK, False, False, None), ("35 °C", RED, True, False, None)]],
                  "State check", "within 16–28 °C?")
        # 第 2 张：顺序检查（危险组合）
        if stage >= 2:
            check_row(s, 3.00, [[("unlock door", DARK, False, False, None)],
                                [("+ turn off alarm", DARK, False, False, None)]],
                      "Sequence check", "door unlocked + alarm off?")   # 11-29：与 EffectShield 规则一致（门未锁且警报关）
            # 11-29 审片：旁白说"单看都没问题"，画面要有对应：动作框下方一行灰字
            # 11-30 第 30 轮：旁白说 "Someone is home, so each action alone looks safe"，屏幕补上原因；加长后改一行左对齐、下移避开框
            text(s, 0.45, 4.12, 8.0, 0.36, [[("someone is home · each passes the state check", GRAY, False, True, None)]], size=18,
                 align=PP_ALIGN.LEFT)
        # 第 3 张：数字
        if stage >= 3:
            numbers(s)
    prs.save(str(OUT))
    print("已生成：", OUT.name, f"（{len(prs.slides)} 张）")


if __name__ == "__main__":
    main()
