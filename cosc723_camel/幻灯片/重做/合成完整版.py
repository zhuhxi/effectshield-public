#!/usr/bin/env python3
"""
把重做的各页合成一份完整 PPT（用户 11-25：要可以下载的完整版）。
顺序：封面 → 第一部分分隔页 → 第 1–6 页 → 第二部分分隔页 → 第 7–10 页 → 第 11 页 Take-aways。
做法：以英文终版为底，只留封面和两张分隔页；各页 .pptx（都由同一个模板生成）的每张幻灯片
按版式名新建一张，整棵形状树复制过去，图片关系（图标）重新挂到新幻灯片上。
先跑一遍各页脚本，保证用的是最新版本。

用法：python 合成完整版.py
输出：上一级目录 CaMeL_COSC723_HongxiZhu_重做版.pptx
"""
import copy
import subprocess
import sys
from pathlib import Path

from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "CaMeL_COSC723_HongxiZhu_英文终版.pptx"
OUT = HERE.parent / "CaMeL_COSC723_HongxiZhu_重做版.pptx"
PAGES = ["第1页_注入对照", "第2页_CaMeL防御", "第3页_实验设置", "第4页_效果与代价", "第5页_跨模型",
         "第6页_取决于策略", "第7页_项目介绍", "第8页_委托程度", "第9页_同样的标签", "第10页_策略该写什么",
         "第11页_要点"]
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def copy_slide(dst_prs, src_slide):
    """把 src_slide 复制成 dst_prs 末尾的一张新幻灯片（同名版式、全部形状、图片关系）。"""
    layout = next(l for l in dst_prs.slide_layouts if l.name == src_slide.slide_layout.name)
    new = dst_prs.slides.add_slide(layout)
    for ph in list(new.placeholders):                   # 新幻灯片自带的占位符先删掉，后面整体复制
        ph._element.getparent().remove(ph._element)
    tree = new.shapes._spTree
    for el in src_slide.shapes._spTree.iterchildren():
        if el.tag.endswith("}nvGrpSpPr") or el.tag.endswith("}grpSpPr"):
            continue
        el2 = copy.deepcopy(el)
        # 图片：把源幻灯片里的图片部件挂到新幻灯片，改写 r:embed
        for blip in el2.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}blip"):
            rid = blip.get(f"{{{R_NS}}}embed")
            if rid:
                part = src_slide.part.related_part(rid)
                blip.set(f"{{{R_NS}}}embed", new.part.relate_to(part, RT.IMAGE))
        tree.append(el2)
    return new


def move(prs, old, new):
    """把第 old 张移到第 new 张的位置（0 起）。"""
    lst = prs.slides._sldIdLst
    el = list(lst)[old]
    lst.remove(el)
    lst.insert(new, el)


def main():
    # 先重跑各页脚本，保证是最新版本
    for name in PAGES:
        r = subprocess.run([sys.executable, str(HERE / f"{name}.py")], cwd=HERE, capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"{name} 生成失败：{r.stderr[-400:]}")
    prs = Presentation(str(SRC))
    lst = prs.slides._sldIdLst
    for i in reversed(range(len(prs.slides))):
        if i not in (0, 1, 7):                          # 只留封面、第一部分分隔页、第二部分分隔页
            prs.part.drop_rel(lst[i].rId)
            lst.remove(lst[i])
    # 删页后内部文件名有空号，新加的幻灯片会和已有文件重名（slide8.xml 重复）：先按顺序重新编号
    prs.part.rename_slide_parts([sid.rId for sid in prs.slides._sldIdLst])
    # 第二部分分隔页的副标题按新讲法改：检验 CaMeL 的两个缺口
    for sh in prs.slides[2].shapes:
        if sh.has_text_frame and sh.text_frame.text.startswith("When the injected value"):
            sh.text_frame.paragraphs[0].runs[0].text = "Testing CaMeL's two gaps in a smart home"
            for r in sh.text_frame.paragraphs[0].runs[1:]:
                r.text = ""
    # 11-29 审片：两张分隔页原是灰底，视频里四周白边像渲染出错，也不在黑蓝红配色里 → 改白底（与内容页一致）
    from pptx.dml.color import RGBColor
    for k in (1, 2):
        bg = prs.slides[k].background.fill
        bg.solid(); bg.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    # 依次复制各页的所有幻灯片到末尾
    counts = {}
    for name in PAGES:
        src = Presentation(str(HERE / f"{name}.pptx"))
        for s in src.slides:
            copy_slide(prs, s)
        counts[name] = len(src.slides)
    # 第二部分分隔页（现在是第 3 张，下标 2）挪到第 7 页之前
    n_part1 = sum(counts[p] for p in PAGES[:6])
    move(prs, 2, 2 + n_part1)
    # 讲稿写进每张幻灯片的备注（讲稿.json，按最终 36 张的顺序；张数对不上就报错，避免错位）
    import json
    notes = json.loads((HERE / "讲稿.json").read_text(encoding="utf-8"))["slides"]
    if len(notes) != len(prs.slides):
        sys.exit(f"讲稿 {len(notes)} 段，幻灯片 {len(prs.slides)} 张，对不上")
    for s, n in zip(prs.slides, notes):
        s.notes_slide.notes_text_frame.text = n["text"]
    prs.part.rename_slide_parts([sid.rId for sid in prs.slides._sldIdLst])   # 存盘前再按最终顺序编号
    # 11-29 审片：约三分之一的内容页借来的底板没有页码，现场提问"回到第 N 张"时对不上 → 每张内容页都补上页码占位符
    #（自动字段，显示真实张号；封面、两张分隔页不加）。视频里页码另外遮掉。
    import copy as _copy
    def _num(sl):
        return [sh for sh in sl.shapes if sh.is_placeholder and "SLIDE_NUMBER" in str(sh.placeholder_format.type)]
    tmpl = next(_num(sl)[0] for sl in prs.slides if _num(sl))
    for k, sl in enumerate(prs.slides):
        if k in (0, 1) or "Part 2" in " ".join(sh.text_frame.text for sh in sl.shapes if sh.has_text_frame):
            continue
        if not _num(sl):
            sl.shapes._spTree.append(_copy.deepcopy(tmpl._element))
    prs.save(str(OUT))
    print("已生成：", OUT.name, f"共 {len(prs.slides)} 张；各页张数：", counts)


if __name__ == "__main__":
    main()
