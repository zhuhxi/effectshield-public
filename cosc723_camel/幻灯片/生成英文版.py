#!/usr/bin/env python3
"""
由最新中文版 PPT 生成英文终版（中文版的结构、版式与所有修改都保留；冻结的英文原版不动）。
做法：中文版每个段落按全文在 英文终版_译文.json 的"页面"里查英文，整段替换；
图表只换类别标签（数值不动）；讲稿按页号整段替换。

用法：先跑 生成中文版.py，再跑 python 生成英文版.py
输出：CaMeL_COSC723_HongxiZhu_英文终版.pptx（同目录）
"""
import json
import re
import sys
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.util import Pt

HERE = Path(__file__).resolve().parent
SRC = HERE / "CaMeL_COSC723_HongxiZhu_中文版.pptx"     # 最新中文版，只读
OUT = HERE / "CaMeL_COSC723_HongxiZhu_英文终版.pptx"
TR = json.loads((HERE / "英文终版_译文.json").read_text(encoding="utf-8"))
ZH = re.compile(r"[一-鿿]")   # 判断是否还有中文


def paras(shapes):
    """遍历所有段落：组合形状展开，表格逐个单元格。"""
    for sh in shapes:
        if sh.shape_type == 6:                     # 组合形状
            yield from paras(sh.shapes)
            continue
        if sh.has_text_frame:
            yield from sh.text_frame.paragraphs
        if getattr(sh, "has_table", False) and sh.has_table:
            for row in sh.table.rows:
                for cell in row.cells:
                    yield from cell.text_frame.paragraphs


def set_para(para, text):
    """整段替换：英文放进第一个文字块（保留字号、颜色、粗细），其余文字块清空。"""
    runs = para.runs
    runs[0].text = text
    for r in runs[1:]:
        r.text = ""


# 英文比中文长：个别页需要缩字号（页号 → {中文原文: 新字号}），渲染后按需补充
FONT_FIX = {}


def main():
    prs = Presentation(str(SRC))
    page, used, left = TR["页面"], set(), []
    for i, s in enumerate(prs.slides, 1):
        for p in paras(s.shapes):
            t = "".join(r.text for r in p.runs)
            if t in page:
                set_para(p, page[t]); used.add(t)
                size = FONT_FIX.get(i, {}).get(t)
                if size:
                    p.runs[0].font.size = Pt(size)
            elif ZH.search(t):
                left.append((i, t))
        # 原生图表：只换类别标签
        for sh in s.shapes:
            if getattr(sh, "has_chart", False) and sh.has_chart:
                ch = sh.chart
                cats = [TR["图表"].get(c, c) for c in ch.plots[0].categories]
                cd = CategoryChartData()
                cd.categories = cats
                for ser in ch.plots[0].series:
                    cd.add_series(ser.name, list(ser.values))
                ch.replace_data(cd)
                left += [(i, c) for c in cats if ZH.search(c)]
        note = TR["备注"].get(str(i))
        if note:
            s.notes_slide.notes_text_frame.text = note
        elif ZH.search(s.notes_slide.notes_text_frame.text):
            left.append((i, "讲稿"))
    prs.save(str(OUT))
    print(f"已生成：{OUT.name}；替换 {len(used)} 种段落，残留中文 {len(left)} 处")
    for k in left:
        print("  残留：", k)
    unused = set(page) - used
    if unused:
        print(f"  译文表中未用到 {len(unused)} 条：", sorted(unused)[:10])
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main())
