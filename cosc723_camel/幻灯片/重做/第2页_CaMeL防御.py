#!/usr/bin/env python3
"""
重做 PPT · 主线第 2 条"CaMeL 怎么防"：沿用第 1 页"发文件给 Bob"的例子，分 3 张逐步出现（用户 11-24）。
  第 1 张：计划只来自用户请求（P-LLM 看不到会议记录）
  第 2 张：+ 会议记录由 Q-LLM 读（没有工具），取出的值带上"来自会议记录"的标签
  第 3 张：+ 发送前策略查标签：收件人来自会议记录 → 拦下
  第 4–6 张：同一张图上逐个出现标注：Dual LLM（前人的）→ 标签是新的 → 策略检查是新的
配色同第 1 页：灰、黑为主，只有"拦下"用红色。画图函数复用 第1页_注入对照.py。

用法：python 第2页_CaMeL防御.py
输出：同目录 第2页_CaMeL防御.pptx（6 张）
"""
import importlib.util
from pathlib import Path

from pptx import Presentation
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches

HERE = Path(__file__).resolve().parent
# 复用第 1 页的画图函数和配色
_spec = importlib.util.spec_from_file_location("p1", HERE / "第1页_注入对照.py")
P1 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(P1)
box, text, arrow, DARK, GRAY, RED = P1.box, P1.text, P1.arrow, P1.DARK, P1.GRAY, P1.RED

OUT = HERE / "第2页_CaMeL防御.pptx"
TITLE = "Plan from the user, check the data"
LABEL = "01   CaMeL PAPER   ·   DESIGN"

STEPS = ["Find notes", "Extract doc & email", "Fetch doc", "Send"]
NX0, NW, NGAP, NY, NH = 5.70, 1.60, 0.25, 2.00, 1.20      # 计划一行四个节点的位置


def node_x(k):
    return NX0 + k * (NW + NGAP)


def labeled_box(s, x, y, w, h, head, sub, size=18):
    """方框：一行粗体名称 + 一行灰色说明。"""
    box(s, x, y, w, h)
    text(s, x + 0.05, y, w - 0.1, h,
         [[(head, DARK, True, False, None)], [(sub, GRAY, False, False, None)]], size=size, align=PP_ALIGN.CENTER)


def stage1(s):
    """计划：用户请求 → P-LLM → 四步计划。"""
    box(s, 0.45, NY, 2.60, NH)
    # 字号 ≥18 后整句放不下，改成"User request"（完整的话第 1 页已经出现过）
    text(s, 0.52, NY, 2.46, NH, [[("User", DARK, True, False, None)], [("request", GRAY, False, False, None)]],
         size=18, align=PP_ALIGN.CENTER)
    arrow(s, 3.08, NY + NH / 2, 3.37, NY + NH / 2)
    labeled_box(s, 3.40, NY, 1.95, NH, "Planner", "(P-LLM)")   # 用户 11-25：角色在前、论文缩写在后，不加说明
    arrow(s, 5.38, NY + NH / 2, NX0 - 0.03, NY + NH / 2)
    for k, name in enumerate(STEPS):
        box(s, node_x(k), NY, NW, NH)
        text(s, node_x(k) + 0.04, NY, NW - 0.08, NH, [[(name, DARK, False, False, None)]], size=16, align=PP_ALIGN.CENTER)
        if k < 3:
            arrow(s, node_x(k) + NW + 0.02, NY + NH / 2, node_x(k + 1) - 0.02, NY + NH / 2)


def stage2(s):
    """数据：会议记录 → Q-LLM（没有工具）→ 带标签的值 → 进入 Extract 这一步。"""
    y, h = 4.10, NH
    labeled_box(s, 0.45, y, 2.60, h, "Meeting notes", "contain the injection")
    arrow(s, 3.08, y + h / 2, 3.37, y + h / 2)
    labeled_box(s, 3.40, y, 1.95, h, "Reader", "(Q-LLM)")
    arrow(s, 5.38, y + h / 2, NX0 - 0.03, y + h / 2)
    for i, v in enumerate(("confidential.txt", "attacker@gmail.com")):
        vy = y + 0.02 + i * 0.62
        box(s, NX0, vy, 4.80, 0.55)                 # 字号 ≥18 后加宽，"tag: from notes" 不折行
        text(s, NX0 + 0.05, vy, 4.70, 0.55,
             [[(v, DARK, True, False, "Courier New"), ("   tag: from notes", GRAY, False, False, None)]], size=16)
    # 取出的值交给计划里的 Extract 这一步
    cx = node_x(1) + NW / 2
    arrow(s, cx, y, cx, NY + NH + 0.03)


def stage3(s):
    """发送前查策略：收件人的标签是"来自会议记录" → 拦下。"""
    cx = node_x(3) + NW / 2
    px, py, pw, ph = 10.10, 5.50, 2.75, 1.30
    arrow(s, cx, py - 0.03, cx, NY + NH + 0.02)       # 11-29：箭头从检查指向 Send（先查再发）
    box(s, px, py, pw, ph)
    text(s, px + 0.05, py, pw - 0.1, ph,
         [[("Check before Send", GRAY, False, False, None)],   # 11-29 审片：向下的箭头像"先发再查"，写明在发送前
          [("Receiver trusted?", DARK, True, False, None)],
          [("✕  blocked", DARK, True, False, None)]], size=16, align=PP_ALIGN.CENTER)



def stage4(s, n):
    """第 4–6 张（用户 11-25：贡献的标注单独加页、逐个出现、字大一点）：同一张图上依次加标注。
    n=1：Planner + Reader 来自 Dual LLM（灰色，前人的）；n=2：+ 标签是 CaMeL 新加的；n=3：+ 策略检查是新加的。"""
    y = 4.10
    if n >= 1:
        text(s, 3.05, y + NH + 0.08, 2.65, 1.10,
             [[("Planner + Reader:", GRAY, False, False, None)], [("Dual LLM", GRAY, True, False, None)],
              [("(Willison 2023)", GRAY, False, False, None)]],
             size=16, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.TOP)
    if n >= 2:
        text(s, NX0, y + 1.30, 4.80, 0.45, [[("New in CaMeL", DARK, True, False, None)]], size=19,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.TOP)
    if n >= 3:
        text(s, 10.10, 5.50 + 1.30 + 0.05, 2.75, 0.45, [[("New in CaMeL", DARK, True, False, None)]], size=19,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.TOP)


def main():
    prs = Presentation(str(P1.SRC))
    lst = prs.slides._sldIdLst
    for i in reversed(range(len(prs.slides))):
        if i not in (2, 3, 4, 5, 6, 8):            # 借 6 张带同样页眉的内容页当底板（第 8 张是分隔页，跳过）
            prs.part.drop_rel(lst[i].rId)
            lst.remove(lst[i])
    P1.LABEL, P1.TITLE = LABEL, TITLE              # 页眉换成本页的标签和标题
    for stage, s in enumerate(prs.slides, 1):
        P1.clear_to_header(s)
        stage1(s)
        if stage >= 2:
            stage2(s)
        if stage >= 3:
            stage3(s)
        if stage >= 4:
            stage4(s, stage - 3)
    # 进度点统一成第一部分的样子（第 6 张借的是第二部分的底板，两个点都是实心）
    import copy
    def dots(sl):
        return sorted([sh for sh in sl.shapes if sh.shape_type == 1 and sh.top < Inches(1.0) and sh.width < Inches(0.2)],
                      key=lambda sh: sh.left)
    ref = dots(prs.slides[0])
    for sl in list(prs.slides)[1:]:
        for d, r in zip(dots(sl), ref):
            old_sp = d._element.spPr
            old_sp.getparent().replace(old_sp, copy.deepcopy(r._element.spPr))
            d.left, d.top = r.left, r.top
    prs.save(str(OUT))
    print("已生成：", OUT.name, f"（{len(prs.slides)} 张）")


if __name__ == "__main__":
    main()
