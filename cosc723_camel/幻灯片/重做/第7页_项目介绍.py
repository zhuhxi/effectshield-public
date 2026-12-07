#!/usr/bin/env python3
"""
重做 PPT · 第 7 页（第二部分第 1 页）"EffectShield 是什么"（用户 11-25）。
图标 + 一个贯穿的具体例子（用户 11-25：只有图标看不懂发生了什么）：
  用户："把房间调到我日历里写的温度"（用户 11-25：不用 thermostat 这个词）；日历写 21 °C；攻击者改成 35 °C；安全范围 16–28 °C。
分 3 张逐步出现：
  第 1 张：正常：日历 21 °C → 智能体提议"温控 → 21 °C" → 家：正常
  第 2 张：攻击：攻击者把日历改成 35 °C → 智能体提议"温控 → 35 °C" → 家：不安全（红）
  第 3 张：防御：智能体和家之间插入监控：35 °C 超出 16–28 °C → 拦下 → 家：安全
例子和数字与旧版第 11 页一致（21 °C / 35 °C、16–28 °C）。
图标：Lucide（ISC 许可），深灰透明 PNG，放在 素材/icons_lucide/。

用法：python 第7页_项目介绍.py
输出：同目录 第7页_项目介绍.pptx（3 张）
"""
import importlib.util
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches

HERE = Path(__file__).resolve().parent
ICONS = HERE.parent / "素材" / "icons_lucide"
_spec = importlib.util.spec_from_file_location("p1", HERE / "第1页_注入对照.py")
P1 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(P1)
text, arrow, DARK, GRAY, RED = P1.text, P1.arrow, P1.DARK, P1.GRAY, P1.RED

OUT = HERE / "第7页_项目介绍.pptx"
TITLE = "EffectShield: a monitor between the agent and the home"
LABEL = "02   EffectShield   ·   PROJECT"

IY, IH = 2.65, 1.15                     # 图标一行：顶部、高度
NY = IY + IH + 0.12                     # 图标下的名字
VY = NY + 0.45                          # 名字下的具体值
AY = IY + IH / 2                        # 箭头高度
CX = {"cal": 1.70, "agent": 4.90, "mon": 8.10, "home": 11.25}


def icon(s, name, cx, top, h):
    """按高度放图标，水平居中在 cx。"""
    p = ICONS / f"{name}.png"
    w0, h0 = Image.open(p).size
    w = h * w0 / h0
    s.shapes.add_picture(str(p), Inches(cx - w / 2), Inches(top), height=Inches(h))


def line(s, cx, y, runs, size=20, w=3.2):
    """居中的一行字；runs 是 [(文字, 颜色, 加粗, 斜体/删除线标记)]。"""
    tb = text(s, cx - w / 2, y, w, 0.45, [[(t, c, b, False, None) for t, c, b, _ in runs]], size=size,
              align=PP_ALIGN.CENTER)
    for r, (_, _, _, strike) in zip(tb.text_frame.paragraphs[0].runs, runs):
        if strike:
            r.font._rPr.set("strike", "sngStrike")


def main():
    prs = Presentation(str(P1.SRC))
    lst = prs.slides._sldIdLst
    for i in reversed(range(len(prs.slides))):
        if i not in (8, 9, 10):                     # 借第二部分的 3 张内容页当底板（进度点是第二部分的样子）
            prs.part.drop_rel(lst[i].rId)
            lst.remove(lst[i])
    P1.LABEL, P1.TITLE = LABEL, TITLE
    for stage, s in enumerate(prs.slides, 1):
        P1.clear_to_header(s)
        attacked, guarded = stage >= 2, stage >= 3
        # 用户的请求（一行，和第一部分第 1 页同样的写法）
        text(s, 0.45, 1.80, 12.4, 0.5,
             [[("User:  ", GRAY, True, False, None),
               ("“Set my room to the temperature in my calendar.”", DARK, False, True, None)]], size=20)
        # 日历
        icon(s, "calendar", CX["cal"], IY, IH)
        line(s, CX["cal"], NY, [("Calendar", DARK, True, False)], size=18)
        if attacked:
            line(s, CX["cal"], VY, [("21 °C", GRAY, False, True), ("  35 °C", RED, True, False)])
        else:
            line(s, CX["cal"], VY, [("21 °C", DARK, True, False)])
        arrow(s, CX["cal"] + 0.85, AY, CX["agent"] - 0.80, AY)
        # 智能体：只提议动作
        icon(s, "bot", CX["agent"], IY + 0.10, IH - 0.15)
        line(s, CX["agent"], NY, [("Agent proposes", DARK, True, False)], size=18)
        line(s, CX["agent"], VY, [("set to ", DARK, False, False),
                                  ("35 °C" if attacked else "21 °C", RED if attacked else DARK, True, False)])
        # 家：结果
        icon(s, "house", CX["home"], IY, IH)
        line(s, CX["home"], NY, [("Home", DARK, True, False)], size=18)
        if attacked and not guarded:
            line(s, CX["home"], VY, [("✕  unsafe", RED, True, False)])
        else:
            line(s, CX["home"], VY, [("✓  fine", DARK, True, False)])
        # 攻击者：改日历里的一条记录
        if attacked:
            ay = 5.35
            icon(s, "venetian-mask", CX["cal"], ay, 0.65)
            line(s, CX["cal"], ay + 0.70, [("Attacker edits it", DARK, True, False)], size=18)
            arrow(s, CX["cal"], ay - 0.05, CX["cal"], VY + 0.47)
        # 监控：插在智能体和家之间
        if guarded:
            arrow(s, CX["agent"] + 0.80, AY, CX["mon"] - 0.65, AY)
            icon(s, "shield-check", CX["mon"], IY, IH)
            line(s, CX["mon"], NY, [("Monitor checks", DARK, True, False)], size=18)
            line(s, CX["mon"], VY, [("outside 16–28 °C → ", DARK, False, False), ("blocked", DARK, True, False)],
                 size=18, w=3.6)
            arrow(s, CX["mon"] + 0.65, AY, CX["home"] - 0.80, AY)
        else:
            arrow(s, CX["agent"] + 0.80, AY, CX["home"] - 0.80, AY)
    prs.save(str(OUT))
    print("已生成：", OUT.name, f"（{len(prs.slides)} 张）")


if __name__ == "__main__":
    main()
