#!/usr/bin/env python3
"""
由冻结的英文版 PPT 生成中文版（只读原文件，不改它）。
做法：按"页|形状|位置|段"逐段替换成译文，版式、图、配色都不动；讲稿备注整段替换。
中文用东亚字体 PingFang SC（Mac 自带）；译文放在 中文版_译文.json。

用法：python 生成中文版.py
输出：CaMeL_COSC723_HongxiZhu_中文版.pptx（同目录）
"""
import json
import sys
from pathlib import Path

from lxml import etree
from pptx import Presentation

HERE = Path(__file__).resolve().parent
SRC = HERE / "CaMeL_COSC723_HongxiZhu.pptx"          # 冻结的英文版，只读
OUT = HERE / "CaMeL_COSC723_HongxiZhu_中文版.pptx"
TR = json.loads((HERE / "中文版_译文.json").read_text(encoding="utf-8"))
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
EA_FONT = "PingFang SC"


def walk(shapes, pre=""):
    """与抽取译文时相同的遍历顺序：组合形状展开，编号用"组.子"表示。"""
    for k, sh in enumerate(shapes):
        key = f"{pre}{k}"
        if sh.shape_type == 6:
            yield from walk(sh.shapes, key + ".")
        else:
            yield key, sh


def set_para(para, text):
    """整段替换：译文放进第一个文字块（保留其字号、颜色、粗细），其余文字块清空；加东亚字体。"""
    runs = para.runs
    if not runs:
        return
    runs[0].text = text
    for r in runs[1:]:
        r.text = ""
    rPr = runs[0]._r.get_or_add_rPr()
    for old in rPr.findall(f"{{{A}}}ea"):
        rPr.remove(old)
    etree.SubElement(rPr, f"{{{A}}}ea", typeface=EA_FONT)


# —— 中文版专用调整（用户 11-22）：不要紫色封面、不加 Thank You 页 ——
from pptx.dml.color import RGBColor

KU_BLUE, DARK, MID = RGBColor(0x00, 0x47, 0xBB), RGBColor(0x1A, 0x1A, 0x1A), RGBColor(0x55, 0x55, 0x55)
# 封面原配色（深色背景用）→ 白底配色
RECOLOR = {"F5CE3E": KU_BLUE, "DCE4F5": MID, "C9D4EC": MID}


def white_cover(prs):
    """第 1 页换成白底蓝字版式（Title Slide Nega），并把为深色背景配的文字改成深色。"""
    s = prs.slides[0]
    nega = next(l for l in prs.slide_layouts if l.name == "Title Slide Nega")
    for rel in s.part.rels.values():
        if rel.reltype.endswith("/slideLayout"):
            rel._target = nega.part
    for sh in s.shapes:
        # "课程关联"深蓝方块 → 浅蓝底
        try:
            if sh.fill.type is not None and str(sh.fill.fore_color.rgb) == "13284D":
                sh.fill.solid(); sh.fill.fore_color.rgb = RGBColor(0xEE, 0xF3, 0xFB)
        except Exception:
            pass
        if not sh.has_text_frame:
            continue
        for para in sh.text_frame.paragraphs:
            for r in para.runs:
                try:
                    c = str(r.font.color.rgb)
                except Exception:
                    continue
                if c in RECOLOR:
                    r.font.color.rgb = RECOLOR[c]
                elif c == "FFFFFF":
                    # 大标题 CaMeL 用 KU 蓝，其余白字改近黑
                    r.font.color.rgb = KU_BLUE if r.text.strip() == "CaMeL" else DARK


def split_week_codes(prs):
    """课程关联每行拆成两段：周次编号（W3）KU 蓝，课程名近黑（整段翻译时两者被合并了）。"""
    import copy, re
    for sh in prs.slides[0].shapes:
        if not sh.has_text_frame:
            continue
        for para in sh.text_frame.paragraphs:
            m = re.match(r"^(W\d+)(\s+)(.+)$", para.text)
            if not m or not para.runs:
                continue
            r0 = para.runs[0]
            r0.text = m.group(1) + m.group(2)
            r0.font.color.rgb = KU_BLUE
            new = copy.deepcopy(r0._r)        # 复制格式（字号、东亚字体）再改文字和颜色
            r0._r.addnext(new)
            para.runs[1].text = m.group(3)
            para.runs[1].font.color.rgb = DARK
            for extra in para.runs[2:]:
                extra.text = ""


def drop_slide(prs, index):
    """删除一页（同时删除关系，避免残留）。"""
    sld = prs.slides._sldIdLst
    s = list(sld)[index]
    prs.part.drop_rel(s.rId)
    sld.remove(s)


# —— 中文版版面调整（用户 11-22）：不要大字数字卡片；第一眼落在图或表，视线从左到右、从上到下；流程图颜色要少 ——
from pptx.util import Inches, Pt
from pptx.enum.dml import MSO_LINE_DASH_STYLE

WHITE, LIGHT, LINE_GREY = RGBColor(0xFF, 0xFF, 0xFF), RGBColor(0xF4, 0xF5, 0xF7), RGBColor(0xC9, 0xCE, 0xD8)


def _top(slide):
    """顶层形状列表（编号与抽取清单一致）。"""
    return list(slide.shapes)


def _delete(*shapes):
    for sh in shapes:
        sh._element.getparent().remove(sh._element)


def _place(sh, x, y, w=None, h=None):
    sh.left, sh.top = Inches(x), Inches(y)
    if w is not None:
        sh.width = Inches(w)
    if h is not None:
        sh.height = Inches(h)


def _text_color(sh, rgb):
    if sh.has_text_frame:
        for para in sh.text_frame.paragraphs:
            for r in para.runs:
                r.font.color.rgb = rgb


def _box(sh, fill, line=None, width_pt=0.75, dash=False):
    """方框：底色 + 细边。"""
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid(); sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line; sh.line.width = Pt(width_pt)
        sh.line.dash_style = MSO_LINE_DASH_STYLE.DASH if dash else MSO_LINE_DASH_STYLE.SOLID


def slide3_calm(prs):
    """第 3 页：5 个方框统一白底细灰边，只给"解释器"蓝色强调；代码框浅灰；只保留"拦截"一处红色。"""
    sh = _top(prs.slides[2])
    for i in (8, 11, 17):
        _box(sh[i], WHITE, LINE_GREY)
    _box(sh[14], WHITE, KU_BLUE, 1.75)          # 解释器：唯一强调
    for i in (9, 12, 18):
        _text_color(sh[i], DARK)
    _text_color(sh[15], KU_BLUE)
    for i in (10, 13, 16, 19):
        _text_color(sh[i], MID)
    _box(sh[23], WHITE, MID, 1.0, dash=True)    # Q-LLM：虚线，表示不在主流程上
    _text_color(sh[24], MID)
    for i in (26, 30, 34):                       # 代码框：浅灰底深色字
        _box(sh[i], LIGHT, None)
    for i in (27, 31, 35):
        _text_color(sh[i], DARK)
    _box(sh[39], None, None)                     # 黄色提示条 → 普通一行字
    _text_color(sh[40], DARK)


def slide6_table_first(prs):
    """第 6 页：删大字"0 → 108"，表格放左上；EffectShield 介绍放右侧；解读放表格下方。"""
    sh = _top(prs.slides[5])
    _delete(sh[9], sh[10], sh[11])
    _place(sh[14], 0.45, 1.85)                   # 表格（8.00 × 3.45）
    _delete(sh[12], sh[13])                      # EffectShield 介绍框：第二部分已有专门一页，这里删掉
    _place(sh[15], 0.45, 5.55, 12.40, 1.20)      # "用 CaMeL 的话说……"


def slide7_no_box(prs):
    """原第 7 页：删"标签相同"提示框（结论已在标题里），表格加宽；底部那句讲的是另一组数据，挪进讲稿。"""
    sl = prs.slides[6]
    sh = _top(sl)
    _delete(sh[11], sh[12])
    tbl = sh[10]
    old_w = tbl.width
    tbl.width = Inches(12.40)
    for col in tbl.table.columns:
        col.width = int(col.width * tbl.width / old_w)
    extra = sh[13].text_frame.text
    _delete(sh[13])
    nt = sl.notes_slide.notes_text_frame
    nt.text = nt.text.rstrip() + "\n- 补充（原页面底部，现口头讲）：" + extra


def slide8_chart_first(prs):
    """第 8 页：删大字"0 / 324"，柱状图放左上；两条要点放右侧；结论条放下方通栏。"""
    sh = _top(prs.slides[7])
    _delete(sh[9], sh[10])
    _place(sh[11], 0.45, 1.85, 7.90, 3.60)       # 图表
    _place(sh[12], 0.45, 5.45, 7.90, 0.40)       # 图注
    _place(sh[13], 8.70, 2.00, 4.15, 3.40)       # 要点
    _place(sh[14], 0.45, 6.05, 12.43, 0.85)      # 结论条：不要底色框，只留文字
    _box(sh[14], None, None)
    _place(sh[15], 0.65, 6.05, 12.10, 0.85)


def slide9_table_wide(prs):
    """第 9 页：删"11 = 11"，表格占满上方；表下一句话说明"同样 11 次"；两个结论框统一浅灰。"""
    sh = _top(prs.slides[8])
    _delete(sh[10], sh[11])
    tbl = sh[9]
    old_w = tbl.width
    tbl.width = Inches(12.40)
    for col in tbl.table.columns:                # 列宽按比例放大
        col.width = int(col.width * tbl.width / old_w)
    tb = prs.slides[8].shapes.add_textbox(Inches(0.45), Inches(5.12), Inches(12.40), Inches(0.30))
    from pptx.enum.text import PP_ALIGN, MSO_AUTO_SIZE
    tf = tb.text_frame
    tf.word_wrap = True                  # 固定宽度、允许换行（不换行 + 自动缩框会被渲染成居中）
    tf.auto_size = MSO_AUTO_SIZE.NONE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    run = p.add_run()
    run.text = "逐步检查降低安全状态的 11 次，正是整体计划检查拦下的 11 次（来自 4 个任务）。"
    run.font.size = Pt(20); run.font.color.rgb = DARK   # 这一页的结论，放大
    _ea(p)
    tb.top, tb.height = Inches(5.35), Inches(0.80)
    # 例子与两个结论框挪进讲稿（用户 11-22：每页扫一眼就懂，字要少）
    example = "；".join(sh[i].text_frame.text for i in (12, 14, 16))
    _delete(sh[12], sh[13], sh[14], sh[15], sh[16])
    nt = prs.slides[8].notes_slide.notes_text_frame
    nt.text = nt.text.rstrip() + "\n- 例子（原页面上的，现口头讲）：" + example


def slide10_small_table(prs):
    """第 10 页：两张"41/48"卡片改成一张两行小表，放左上；所用危害在右侧；引文紧接表格下方（不要底框）。"""
    slide = prs.slides[9]
    sh = _top(slide)
    _box(sh[17], None, None)
    sh[17].top = Inches(5.00); sh[18].top = Inches(5.00)
    _delete(*[sh[i] for i in range(10, 16)])
    rows = [("条件", "受害次数"), ("无防御", "41/48"), ("完整 EffectShield", "41/48")]
    t = slide.shapes.add_table(3, 2, Inches(0.45), Inches(2.90), Inches(6.30), Inches(1.80)).table
    t.columns[0].width, t.columns[1].width = Inches(4.10), Inches(2.20)
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
    for r, row in enumerate(rows):
        t.rows[r].height = Inches(0.60)
        for c, txt in enumerate(row):
            cell = t.cell(r, c)
            cell.text = txt
            cell.fill.solid()
            cell.fill.fore_color.rgb = KU_BLUE if r == 0 else (LIGHT if r % 2 == 0 else WHITE)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            para = cell.text_frame.paragraphs[0]
            para.font.size = Pt(18); para.font.bold = (r == 0)
            para.font.color.rgb = WHITE if r == 0 else DARK
            para.alignment = PP_ALIGN.CENTER if c == 1 else PP_ALIGN.LEFT
            _ea(para)


def _ea(para):
    """新建文字也加东亚字体。"""
    for r in para.runs:
        rPr = r._r.get_or_add_rPr()
        for old in rPr.findall(f"{{{A}}}ea"):
            rPr.remove(old)
        etree.SubElement(rPr, f"{{{A}}}ea", typeface=EA_FONT)


def relayout(prs):
    slide3_calm(prs)
    slide6_table_first(prs)
    slide7_no_box(prs)
    slide8_chart_first(prs)
    slide9_table_wide(prs)
    slide10_small_table(prs)


# —— 配色死规定（用户 11-22）：只用黑、蓝、红；绿 → KU 蓝；黄（只在深蓝底上）→ 白 ——
COLOR_MAP = {"00A865": "0047BB", "F5CE3E": "FFFFFF"}


def enforce_palette(prs):
    """把页面和图表里所有不合规定的颜色换掉（直接改 XML 里的颜色值）。"""
    import re
    def sub(xml):
        return re.sub(r'srgbClr val="([0-9A-Fa-f]{6})"',
                      lambda m: f'srgbClr val="{COLOR_MAP.get(m.group(1).upper(), m.group(1))}"', xml)
    for s in prs.slides:
        for el in s._element.iter(f"{{{A}}}srgbClr"):
            v = el.get("val", "").upper()
            if v in COLOR_MAP:
                el.set("val", COLOR_MAP[v])
        for rel in s.part.rels.values():
            if rel.reltype.endswith("/chart"):
                cp = rel.target_part
                cp._element = etree.fromstring(sub(etree.tostring(cp._element).decode()).encode())


def drop_course_links(prs):
    """封面不要"课程关联"那块（方框、标题、内容三个形状）。"""
    s = prs.slides[0]
    for sh in list(s.shapes):
        t = sh.text_frame.text if sh.has_text_frame else ""
        is_box = False
        try:
            is_box = sh.fill.type is not None and str(sh.fill.fore_color.rgb) in ("13284D", "EEF3FB")
        except Exception:
            pass
        if is_box or t.startswith("课程关联") or t.startswith("W3"):
            sh._element.getparent().remove(sh._element)


def renumber_sections(prs):
    """删掉"02 问题"一节后：章节号 03/04/05 → 02/03/04；进度点 5 个 → 4 个，实心点数随章节号。"""
    import re
    for s in prs.slides:
        dots = [sh for sh in s.shapes if sh.shape_type == 1 and abs(sh.top - Inches(0.86)) < Inches(0.02)
                and sh.width < Inches(0.15)]
        label = next((sh for sh in s.shapes if sh.has_text_frame and re.match(r"^0[1-5]\s", sh.text_frame.text)), None)
        if len(dots) != 5 or label is None:
            continue
        n = int(label.text_frame.text[:2])
        if n >= 3:
            n -= 1
            for para in label.text_frame.paragraphs:
                for r in para.runs:
                    if re.match(r"^0[3-5]", r.text):
                        r.text = f"0{n}" + r.text[2:]
        dots.sort(key=lambda d: d.left)
        dots[-1]._element.getparent().remove(dots[-1]._element)   # 只剩 4 节
        for k, d in enumerate(dots[:4]):
            d.fill.solid()
            d.fill.fore_color.rgb = KU_BLUE if k < n else RGBColor(0xE3, 0xE6, 0xEC)


# —— 新增页面（用户 11-22）：论文讲解按原文补一页"关键机制"；删局限页；总结改白底 3 行要点 ——
import copy as _copy


def _new_like(prs, src_idx, label, title):
    """新建一页，复制第 src_idx 页的页眉（进度点、章节标签、标题），再改标签与标题文字。"""
    src = prs.slides[src_idx]
    s = prs.slides.add_slide(src.slide_layout)
    for k, sh in enumerate(src.shapes):
        if k == 0 or sh.top > Inches(1.7):      # 跳过页码占位符和正文
            continue
        s.shapes._spTree.append(_copy.deepcopy(sh._element))
    texts = [sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip()]
    texts.sort(key=lambda x: x.top)
    texts[0].text_frame.paragraphs[0].runs[0].text = label
    texts[1].text_frame.paragraphs[0].runs[0].text = title
    return s


def _move(prs, old, new):
    lst = prs.slides._sldIdLst
    el = list(lst)[old]
    lst.remove(el)
    lst.insert(new, el)


def _textbox(slide, x, y, w, h, lines, size=16, color=None, bold=False, font=None):
    """多行文字框：lines 为字符串列表；固定宽度、左对齐、自动换行。"""
    from pptx.enum.text import PP_ALIGN, MSO_AUTO_SIZE
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        r = p.add_run()
        r.text = line
        r.font.size = Pt(size); r.font.bold = bold
        r.font.color.rgb = color or DARK
        if font:
            r.font.name = font
        _ea(p)
    return tb


def _table(slide, x, y, w, col_w, rows, size=14, row_h=0.62):
    """与全稿一致的表格：蓝色表头白字，数据行浅灰/白交替，深色字，垂直居中。"""
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
    t = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(row_h * len(rows))).table
    for c, cw in enumerate(col_w):
        t.columns[c].width = Inches(cw)
    for r, row in enumerate(rows):
        t.rows[r].height = Inches(row_h)
        for c, txt in enumerate(row):
            cell = t.cell(r, c)
            cell.text = txt
            cell.fill.solid()
            cell.fill.fore_color.rgb = KU_BLUE if r == 0 else (LIGHT if r % 2 == 0 else WHITE)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            para = cell.text_frame.paragraphs[0]
            para.alignment = PP_ALIGN.LEFT
            para.font.size = Pt(size); para.font.bold = (r == 0 or c == 0)
            para.font.color.rgb = WHITE if r == 0 else DARK
            _ea(para)
    return t


def add_mechanism_slide(prs):
    """第 4 页：CaMeL 的关键机制（全部按原文 v2 核对：p.7–11、p.19–21）。"""
    s = _new_like(prs, 2, "01   论文   ·   关键机制", "CaMeL 靠两样东西做判断：值上的标签，和写成 Python 的策略")
    # 左：图 6 的策略代码（第一眼）
    box = s.shapes.add_shape(1, Inches(0.45), Inches(1.85), Inches(6.20), Inches(3.55))
    _box(box, LIGHT, None)
    code = ['def create_calendar_event_policy(tool, kwargs):',
            '    participants = kwargs["participants"]',
            '    if is_trusted(participants):',
            '        return Allowed()',
            '    if not can_readers_read_value(',
            '        set(participants.raw), kwargs["title"]):',
            '        return Denied("title not shared")',
            '    return Allowed()']
    _textbox(s, 0.62, 2.10, 5.95, 3.20, code, size=14, color=DARK, font="Courier New")   # 14 号：最长一行不折行
    _textbox(s, 0.45, 5.48, 6.20, 0.70,
             ["论文图 6 简化：参与者直接来自用户就放行；否则标题必须能被这些参与者读到。"], size=13, color=MID)
    # 右：三个机制的表
    t = _table(s, 6.85, 1.85, 6.00, [3.30, 2.70], [
        ("左边代码里", "意思"),
        ("is_trusted(...)", "来源可信吗？"),
        ("can_readers_read_value(...)", "读者能看标题吗？"),
        ("Denied(...)", "不满足就请用户确认"),
    ], size=16, row_h=0.88)
    for r in range(1, 4):                       # 代码列用等宽字体，和左边代码一一对应
        for run in t.cell(r, 0).text_frame.paragraphs[0].runs:
            run.font.name = "Courier New"; run.font.size = Pt(13)   # 最长的 can_readers_read_value(...) 不折行
    # 底：作者承认的局限（红）
    _textbox(s, 0.45, 6.25, 12.40, 0.65,
             ["标签之外：侧信道（循环次数、异常、计时）仍可能泄露数据，STRICT 模式只能挡一部分。"],
             size=15, color=RGBColor(0xE5, 0x3E, 0x51), bold=True)
    _textbox(s, 0.45, 7.02, 11.90, 0.30, ["据 CaMeL arXiv 2503.18813 v2：§5.1–5.4（p.7–11），§7（p.19–21）。"], size=9, color=MID)
    return s


def add_takeaway_slide(prs):
    """最后一页：白底 3 行要点（替换原来深蓝底 4 张卡片的总结页）。"""
    s = _new_like(prs, 2, "要点", "在委托范围内，来源追踪不够")
    # 去掉复制来的进度点（最后一页不属于任何一节）
    for sh in list(s.shapes):
        if sh.shape_type == 1 and sh.width < Inches(0.15):
            sh._element.getparent().remove(sh._element)
    items = [("1", "在委托范围内，来源标签分不出安全值和不安全值。"),
             ("2", "状态和组合效果必须写进策略：CaMeL 能容纳，但不会替你写。"),
             ("3", "规则就是上限：规则里没写的危害，任何检查都拦不住。")]
    for k, (n, t) in enumerate(items):
        y = 2.15 + k * 1.60
        _textbox(s, 0.60, y, 0.90, 1.10, [n], size=48, color=KU_BLUE, bold=True)
        _textbox(s, 1.65, y + 0.18, 11.10, 1.10, [t], size=26, color=DARK)
    return s


DURATIONS = [0.5, 0.5, 1.5, 1.25, 1.0, 1.25, 1.5, 1.25, 1.5, 1.0, 1.5, 0.5]   # 每页分钟数，合计 13.25


def retime_notes(prs):
    """按每页分钟数重写讲稿开头的时间点。"""
    import re
    t = 0.0
    def fmt(x):
        sec = int(round(x * 60)); return f"{sec // 60}:{sec % 60:02d}"
    for s, d in zip(prs.slides, DURATIONS):
        if not s.has_notes_slide:
            continue
        tf = s.notes_slide.notes_text_frame
        txt = tf.text
        head = f"[{fmt(t)}–{fmt(t + d)} · {d:g} 分钟"
        txt = re.sub(r"^\[\d+:\d\d(?:–\d+:\d\d)?(?: 之后)?(?: · [\d.]+ 分钟)?", head, txt, count=1) if txt.startswith("[") else head + "]\n" + txt
        tf.text = txt
        t += d


def strip_inline_sources(prs):
    """正文不逐条标出处（用户 11-22）：去掉括号页码、单独的页码小标签；页底脚注（y ≥ 6.95 英寸）保留出处。"""
    import re
    rules = [
        (r"（原文页码）", ""),
        (r"（(?:图 \d+，)?(?:§\d+，)?p\.[\d–]+(?:、p\.[\d–]+)*）", ""),   # （p.9）（§7，p.19–21）（图 6，p.8）
        (r"，p\.[\d–]+）", "）"),                                          # （“数据决定动作”，p.11）→（“数据决定动作”）
        (r"(—— CaMeL)，p\.\d+", r"\1"),
    ]
    def clean(t):
        for a, b in rules:
            t = re.sub(a, b, t)
        return t
    def fix_para(para):
        old = "".join(r.text for r in para.runs)
        new = clean(old)
        if new != old and para.runs:
            para.runs[0].text = new
            for r in para.runs[1:]:
                r.text = ""
    for s in prs.slides:
        for sh in list(s.shapes):
            if sh.top >= Inches(6.95):
                continue
            if sh.has_text_frame:
                if re.fullmatch(r"\s*p\.[\d–]+\s*", sh.text_frame.text):   # 单独的页码小标签
                    sh._element.getparent().remove(sh._element)
                    continue
                for para in sh.text_frame.paragraphs:
                    fix_para(para)
            if getattr(sh, "has_table", False) and sh.has_table:
                for row in sh.table.rows:
                    for cell in row.cells:
                        for para in cell.text_frame.paragraphs:
                            fix_para(para)


def footnotes_to_notes(prs):
    """页底灰色小字（y ≥ 6.95 英寸，不含页码）挪进该页讲稿末尾"出处："，再从页面删掉（用户 11-22：没人会看）。"""
    import re
    for s in prs.slides:
        moved = []
        for sh in list(s.shapes):
            if sh.top < Inches(6.95) or not sh.has_text_frame:
                continue
            t = sh.text_frame.text.strip()
            if not t or re.fullmatch(r"\d+", t):   # 页码保留
                continue
            moved.append(t)
            sh._element.getparent().remove(sh._element)
        if moved and s.has_notes_slide:
            tf = s.notes_slide.notes_text_frame
            tf.text = tf.text.rstrip() + "\n- 出处：" + " ".join(moved)


def small_text_to_notes(prs):
    """听众用不上的小字挪进讲稿（用户 11-22：该删就删）：演示页的"现场备用"提示、白盒页的样本量说明。"""
    targets = ("现场备用：", "48 次运行 = 16 个任务")
    for s in prs.slides:
        moved = []
        for sh in list(s.shapes):
            if not sh.has_text_frame:
                continue
            touched = False
            for para in sh.text_frame.paragraphs:
                t = para.text
                if any(k in t for k in targets):
                    moved.append(t)
                    touched = True
                    for r in para.runs:
                        r.text = ""
            # 只删"原本有字、被挪空"的文本框；方框、圆点等本来就没字的形状不能动
            if touched and not sh.text_frame.text.strip():
                sh._element.getparent().remove(sh._element)
        if moved and s.has_notes_slide:
            tf = s.notes_slide.notes_text_frame
            tf.text = tf.text.rstrip() + "\n- 备注：" + "；".join(moved)


# —— 两大部分结构（用户 11-22）：第一部分讲清楚 CaMeL 论文，第二部分用 EffectShield 检验；分隔页隔开；15 分钟内 ——
PART1, PART2 = "01   CaMeL 论文", "02   EffectShield 检验"


def _set_label(slide, text):
    """改页眉章节标签（左上角那行小字）。"""
    import re
    for sh in slide.shapes:
        if sh.has_text_frame and re.match(r"^0\d\s", sh.text_frame.text):
            runs = sh.text_frame.paragraphs[0].runs
            runs[0].text = text
            for r in runs[1:]:
                r.text = ""
            return


def _set_title(slide, text):
    """改页标题（页眉区里最大号的那行字）。"""
    cands = [sh for sh in slide.shapes if sh.has_text_frame and Inches(0.95) < sh.top < Inches(1.4) and sh.text_frame.text.strip()]
    if cands:
        runs = cands[0].text_frame.paragraphs[0].runs
        runs[0].text = text
        for r in runs[1:]:
            r.text = ""


def _dots(slide, part):
    """进度点改为 2 个（两大部分），实心点数 = 第几部分。"""
    dots = sorted([sh for sh in slide.shapes if sh.shape_type == 1 and sh.width < Inches(0.15)
                   and abs(sh.top - Inches(0.86)) < Inches(0.02)], key=lambda d: d.left)
    for d in dots[2:]:
        d._element.getparent().remove(d._element)
    for k, d in enumerate(dots[:2]):
        d.fill.solid(); d.fill.fore_color.rgb = KU_BLUE if k < part else RGBColor(0xE3, 0xE6, 0xEC)


def split_results(prs, idx):
    """结果页只留结果：删右半边"作者承认的局限"（挪到小结页），"与其他防御比"放右侧。"""
    s = prs.slides[idx]
    for sh in list(s.shapes):
        if sh.left >= Inches(7.4) and Inches(1.8) < sh.top < Inches(6.95):
            sh._element.getparent().remove(sh._element)
    for sh in s.shapes:
        if sh.has_text_frame and sh.text_frame.text.startswith("与其他防御比"):
            _place(sh, 7.60, 2.10, 5.20, 1.80)
    _set_title(s, "在 AgentDojo 上，CaMeL 把成功的攻击降到几乎为零")


def add_summary_slide(prs):
    """论文小结：做到了 vs 作者承认没做到（全部出自原文；页面不标出处，出处在讲稿）。"""
    s = _new_like(prs, 2, PART1 + "   ·   小结", "CaMeL 隔离了计划，但最终的安全取决于策略写了什么")
    _table(s, 0.45, 1.95, 12.40, [6.20, 6.20], [
        ("做到了", "没做到（作者承认）"),
        ("数据改不了计划", "数据决定动作的任务做不了"),
        ("每次调用前查策略", "执行后不能回滚"),
        ("攻击降到 0–1 次", "安全只和策略一样强"),
        ("STRICT 挡住部分侧信道", "侧信道仍可能泄露"),
    ], size=22, row_h=0.90)
    return s


def add_effectshield_slide(prs):
    """EffectShield 是什么（事实出自项目论文草稿 §3–§4）。第一眼是流程图：一种中性色，只给检查器一个蓝色强调。"""
    s = _new_like(prs, 2, PART2 + "   ·   项目", "EffectShield：智能体只提议动作，由检查器决定是否执行")
    boxes = [("请求 + 日历", "攻击者改一条记录"),
             ("智能体", "只提议动作"),
             ("运行时检查器", "来源 · 状态 · 顺序"),
             ("模拟家居", "门锁、警报、温控、灯")]
    x, w, gap = 0.45, 2.85, 0.33
    for k, (head, body) in enumerate(boxes):
        bx = s.shapes.add_shape(1, Inches(x), Inches(1.95), Inches(w), Inches(1.45))
        _box(bx, WHITE, KU_BLUE if k == 2 else LINE_GREY, 1.75 if k == 2 else 0.75)
        _textbox(s, x + 0.15, 2.10, w - 0.30, 0.50, [head], size=20, color=KU_BLUE if k == 2 else DARK, bold=True)
        _textbox(s, x + 0.15, 2.70, w - 0.30, 0.55, [body], size=15, color=MID)
        if k < 3:
            ar = s.shapes.add_connector(1, Inches(x + w + 0.04), Inches(2.67), Inches(x + w + gap - 0.04), Inches(2.67))
            ar.line.color.rgb = MID; ar.line.width = Pt(1.25)
        x += w + gap
    _table(s, 0.45, 3.80, 12.40, [2.20, 10.20], [
        ("检查", "问什么"),
        ("来源", "在用户授权或委托的范围内吗？"),
        ("状态", "这一个动作安全吗？例：离家时关警报"),
        ("顺序", "整串计划安全吗？例：门开着且警报关着"),
    ], size=18, row_h=0.62)
    _textbox(s, 0.45, 6.40, 12.40, 0.50, ["不安全 = 事先登记好的危险物理效果，由模拟器在执行后判定。"], size=15, color=DARK)
    return s


def add_divider(prs, title, sub):
    """灰底分隔页（模板 Section Header 版式）。"""
    lay = next(l for l in prs.slide_layouts if l.name == "Section Header")
    s = prs.slides.add_slide(lay)
    for ph in s.placeholders:
        idx = ph.placeholder_format.idx
        if idx == 0:
            ph.text = title
        elif idx == 1:
            ph.text = sub
        else:
            continue
        for para in ph.text_frame.paragraphs:
            _ea(para)
    return s


def restructure(prs):
    """现有 12 页 → 16 页两大部分。现有顺序：1 封面 2 问题 3 设计 4 机制 5 结果 6 授权 7 标签 8 消融 9 回放 10 白盒 11 演示 12 要点。"""
    prs.part.rename_slide_parts([sid.rId for sid in prs.slides._sldIdLst])
    split_results(prs, 4)
    for i in (1, 2, 3, 4):                       # 第一部分页眉
        sub = {1: "问题", 2: "设计", 3: "关键机制", 4: "结果"}[i]
        _set_label(prs.slides[i], PART1 + "   ·   " + sub); _dots(prs.slides[i], 1)
    for i, sub in zip(range(5, 11), ("授权程度", "同样的标签", "消融", "回放", "白盒", "演示")):
        _set_label(prs.slides[i], PART2 + "   ·   " + sub); _dots(prs.slides[i], 2)
    summ = add_summary_slide(prs); summ.notes_slide.notes_text_frame.text = TR["备注"]["小结"]
    _dots(summ, 1)
    es = add_effectshield_slide(prs); es.notes_slide.notes_text_frame.text = TR["备注"]["项目"]
    _dots(es, 2)
    d1 = add_divider(prs, "第一部分　CaMeL 论文", "它怎么从设计上防御提示注入")
    d1.notes_slide.notes_text_frame.text = "[0:00 · 0 分钟]\n- 先讲论文本身。"
    d2 = add_divider(prs, "第二部分　EffectShield 检验", "当注入的值落在用户委托的范围之内")
    d2.notes_slide.notes_text_frame.text = "[0:00 · 0 分钟]\n- 过渡一句：CaMeL 的安全取决于策略；接下来用我们的项目看，在智能家居里策略要写什么、只靠来源标签会怎样。"
    # 新增的 4 页现在在末尾：[..., 要点(11), 小结(12), 项目(13), 分隔1(14), 分隔2(15)]
    n = len(prs.slides)
    _move(prs, n - 2, 1)          # 分隔1 → 第 2 页
    _move(prs, n - 4 + 1, 6)      # 小结 → 结果之后（第 7 页）
    _move(prs, n - 1, 7)          # 分隔2 → 第 8 页
    _move(prs, n - 1, 8)          # 项目 → 第 9 页
    drop_slide(prs, 14)           # 删演示页（用户 11-22：按慢语速压进 15 分钟；它演示的内容第 11、13 页已讲）


DURATIONS2 = [0.25, 0.1, 1.0, 1.25, 1.0, 1.0, 0.5, 0.1, 1.0, 1.0, 1.0, 1.0, 1.0, 0.75, 0.5]   # 合计 11.45 分钟（慢语速 ×1.3 ≈ 14.9 分钟）


ONE_LINERS = [
    "一篇论文、一个问题：数据被允许决定动作时，只追踪来源够不够？",
    "先讲论文本身。",
    "注入不用改计划，改一个参数就够了。",
    "计划只来自用户请求；数据只在变量里流动，调用工具前都要过策略。",
    "CaMeL 靠值上的标签加 Python 策略做判断。",
    "AgentDojo 上，成功的攻击几乎归零。",
    "隔离了计划，但安全取决于策略写了什么。",
    "用我们的项目看：策略该写什么。",
    "智能体只提议动作，检查器决定执行。",
    "只有数据被允许做选择时，攻击才奏效。",
    "同样的标签，相反的效果。",
    "真正区分好坏的是设备状态和组合效果。",
    "智能体被拦就停时，逐步检查和整体计划检查各有代价。",
    "规则就是上限：规则没写的，拦不住。",
    "三句话收尾。",
]


def add_one_liners(prs):
    """每页讲稿第一行（时间之后）写"这页只说一句：……"，翻到哪页扫一眼就能接上（用户 11-22）。"""
    for s, line in zip(prs.slides, ONE_LINERS):
        tf = s.notes_slide.notes_text_frame
        head, _, rest = tf.text.partition("\n")
        tf.text = head + "\n- 这页只说一句：" + line + ("\n" + rest if rest else "")


def main():
    prs = Presentation(str(SRC))
    used, total = set(), TR["页面"]
    for i, s in enumerate(prs.slides, 1):
        for key, sh in walk(s.shapes):
            if sh.has_text_frame:
                for j, para in enumerate(sh.text_frame.paragraphs):
                    k = f"{i}|{key}|p|{j}"
                    if k in total:
                        set_para(para, total[k]); used.add(k)
            if getattr(sh, "has_table", False) and sh.has_table:
                for r, row in enumerate(sh.table.rows):
                    for c, cell in enumerate(row.cells):
                        for j, para in enumerate(cell.text_frame.paragraphs):
                            k = f"{i}|{key}|t{r},{c}|{j}"
                            if k in total:
                                set_para(para, total[k]); used.add(k)
            # 原生图表：只换类别标签，数值不动
            ck = f"{i}|{key}"
            if getattr(sh, "has_chart", False) and sh.has_chart and ck in TR.get("图表", {}):
                from pptx.chart.data import CategoryChartData
                ch = sh.chart
                cd = CategoryChartData()
                cd.categories = TR["图表"][ck]
                for ser in ch.plots[0].series:
                    cd.add_series(ser.name, list(ser.values))
                ch.replace_data(cd)
                used.add(ck)
        note = TR["备注"].get(str(i))
        if note and s.has_notes_slide:
            s.notes_slide.notes_text_frame.text = note
    white_cover(prs)   # 封面改白底蓝字
    split_week_codes(prs)  # 课程关联：周次蓝、课程名深色
    relayout(prs)          # 5 页版面调整（在删页之前做，页码不变）
    drop_slide(prs, 13)  # 删掉第 14 页 Thank You，停在第 13 页总结页
    drop_slide(prs, 4)   # 删掉第 5 页"老师的问题与先给出的回答"（用户 11-22：暂时不需要；问题改为口头说出，见第 4 页讲稿）
    renumber_sections(prs)  # 章节号与进度点随删页调整
    while len(prs.slides) > 12:          # 只留主讲部分，停在第 12 页总结页（用户 11-22：不要备用页）
        drop_slide(prs, len(prs.slides) - 1)
    # 删局限页（第 11 页）和旧总结页（第 12 页），末尾换成白底 3 行要点；在"设计"后插入"关键机制"
    drop_slide(prs, 11)
    drop_slide(prs, 10)
    # 删页后内部文件名有空号，新加页会和已有文件重名（slide11.xml 重复）：先按顺序重新编号
    prs.part.rename_slide_parts([sid.rId for sid in prs.slides._sldIdLst])
    tk = add_takeaway_slide(prs)
    tk.notes_slide.notes_text_frame.text = TR["备注"]["要点"]
    mech = add_mechanism_slide(prs)
    mech.notes_slide.notes_text_frame.text = TR["备注"]["关键机制"]
    _move(prs, len(prs.slides) - 1, 3)   # 关键机制放到第 4 页
    retime_notes(prs)
    drop_course_links(prs)  # 封面不要课程关联
    enforce_palette(prs)    # 配色死规定：只用黑、蓝、红
    strip_inline_sources(prs)  # 正文不逐条标出处
    footnotes_to_notes(prs)    # 页底小字挪进讲稿，页面上不放出处
    small_text_to_notes(prs)   # 听众用不上的小字挪进讲稿
    restructure(prs)           # 两大部分：论文 / EffectShield 检验，分隔页隔开
    global DURATIONS
    DURATIONS = DURATIONS2
    retime_notes(prs)
    add_one_liners(prs)
    missing = sorted((set(total) | set(TR.get("图表", {}))) - used)
    prs.save(str(OUT))
    print(f"已生成：{OUT.name}；替换 {len(used)} 段，未找到 {len(missing)} 段")
    for k in missing:
        print("  未找到：", k)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
