#!/usr/bin/env python3
"""
重做 PPT · 第 11 页 Take-aways：整场收尾（用户 11-25）。三句话，一句对应一段，分 3 张一句一句出现：
  1. CaMeL：数据改不了计划，AgentDojo 上几乎挡住所有攻击（第一部分，第 1–5 页）
  2. 当用户让数据做决定时，来源标签分不出好坏（第二部分，第 8–9 页）
  3. 策略要检查效果：设备状态和动作组合（第二部分，第 10 页）
标题把两部分合成一句："Track the source, then check the effect"。
版式沿用旧版要点页：蓝色大号数字 + 一句话；只用黑、蓝、红；字号 ≥24 磅。画图函数复用 第1页_注入对照.py。

用法：python 第11页_要点.py
输出：同目录 第11页_要点.pptx（3 张）
"""
import importlib.util
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("p1", HERE / "第1页_注入对照.py")
P1 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(P1)
text, DARK = P1.text, P1.DARK
BLUE = RGBColor(0x00, 0x47, 0xBB)

OUT = HERE / "第11页_要点.pptx"
TITLE = "Track the source, then check the effect"
LABEL = "Take-aways"

POINTS = [
    "In CaMeL, data cannot change the plan, so almost every attack fails.",   # 用户 11-25：原句绕口
    "If data decides, safe and unsafe values get the same tag.",   # 用户 11-25：要简单、不能有歧义（一样的是标签，不是值）
    "The policy must check the effect: device state and action sequences.",
]


def main():
    prs = Presentation(str(P1.SRC))
    lst = prs.slides._sldIdLst
    for i in reversed(range(len(prs.slides))):
        if i not in (8, 9, 10):                     # 借 3 张带同样页眉的内容页当底板
            prs.part.drop_rel(lst[i].rId)
            lst.remove(lst[i])
    P1.LABEL, P1.TITLE = LABEL, TITLE
    for stage, s in enumerate(prs.slides, 1):
        P1.clear_to_header(s)
        for k in range(stage):                      # 第 stage 张显示前 stage 句
            y = 2.10 + k * 1.55
            text(s, 0.60, y, 0.90, 1.10, [[(str(k + 1), BLUE, True, False, None)]], size=44)
            text(s, 1.65, y, 11.10, 1.10, [[(POINTS[k], DARK, False, False, None)]], size=26)
    prs.save(str(OUT))
    print("已生成：", OUT.name, f"（{len(prs.slides)} 张）")


if __name__ == "__main__":
    main()
