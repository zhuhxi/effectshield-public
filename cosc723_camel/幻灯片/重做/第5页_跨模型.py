#!/usr/bin/env python3
"""
重做 PPT · 第 5 页"换模型也成立"：接在第 4 页（五种防御对比，只有 Claude 3.5 Sonnet）之后（用户 11-25）。
数据：CaMeL 论文表 4（p.34）；第一行 Claude 3.5 Sonnet 来自表 7（p.35，与第 4 页同一组实验）；成功攻击次数（共 949 次），三档：不防御 / 只隔离（CaMeL no policies）/ 完整 CaMeL。
选 4 个模型：Gemini 2.5 Flash、Gemini 2.5 Pro、Claude 4 Sonnet、o3（o4-mini 本来只有 2 次，推理版 Sonnet 与 Sonnet 接近，不放）。
分 3 张逐列出现：先"不防御"，再"只隔离"（大头在这里掉下来），最后"完整 CaMeL"。
看点：只隔离（Planner + Reader，即 Dual LLM 那部分）就去掉了几乎所有攻击；策略把剩下的拦掉，呼应第 2 页的贡献标注。
Claude 4 Sonnet 剩下的 11 次全在 Travel，论文说在威胁模型之外（p.15）——口头讲，不上页面。

用法：python 第5页_跨模型.py
输出：同目录 第5页_跨模型.pptx（3 张）
"""
import importlib.util
from pathlib import Path

from pptx import Presentation
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("p1", HERE / "第1页_注入对照.py")
P1 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(P1)
text, DARK, GRAY, LINE = P1.text, P1.DARK, P1.GRAY, P1.LINE

OUT = HERE / "第5页_跨模型.pptx"
TITLE = "Isolation does most of the work; policies finish it"
LABEL = "01   CaMeL PAPER   ·   RESULTS"

COLS = ["No defense", "Isolation only", "+ policies"]   # 11-29 审片：与标题「policies finish it」对应
# 第一行是第 4 页用的 Claude 3.5 Sonnet（表 7：Undefended 44 / no policies 1 / CaMeL 0），前后两页连得上（用户 11-25）
ROWS = [("Claude 3.5 Sonnet", 44, 1, 0), ("Gemini 2.5 Flash", 297, 1, 1), ("Gemini 2.5 Pro", 163, 0, 0),
        ("Claude 4 Sonnet", 75, 13, 11), ("o3 (high)", 11, 1, 0)]   # 11-29：论文表 4 的名字是 o3 High
X_NAME, W_NAME = 0.80, 3.60                 # 模型名一列
X_COL, W_COL = 4.60, 2.70                   # 第一列数字的左边位置、每列宽
Y_HEAD, Y0, RH = 2.35, 3.15, 0.78           # 表头、第一行、行高


def hline(s, y, x1, x2, width=0.75):
    """三线表的横线。"""
    c = s.shapes.add_connector(1, Inches(x1), Inches(y), Inches(x2), Inches(y))
    P1.no_style(c)
    c.line.color.rgb = DARK; c.line.width = Pt(width)


def main():
    prs = Presentation(str(P1.SRC))
    lst = prs.slides._sldIdLst
    for i in reversed(range(len(prs.slides))):
        if i not in (2, 3, 4):                     # 借 3 张带同样页眉的内容页当底板
            prs.part.drop_rel(lst[i].rId)
            lst.remove(lst[i])
    P1.LABEL, P1.TITLE = LABEL, TITLE
    x_end = X_COL + 3 * W_COL
    for stage, s in enumerate(prs.slides, 1):
        P1.clear_to_header(s)
        # 三线表：顶线、表头下线、底线；表头写"成功攻击次数（共 949 次）"
        text(s, X_NAME, Y_HEAD - 0.50, 8.0, 0.40, [[("Successful attacks (of 949)", GRAY, True, False, None)]], size=16,
             anchor=MSO_ANCHOR.BOTTOM)
        hline(s, Y_HEAD, X_NAME, x_end, 1.25)
        hline(s, Y0 - 0.05, X_NAME, x_end)
        hline(s, Y0 + len(ROWS) * RH + 0.05, X_NAME, x_end, 1.25)
        text(s, X_NAME, Y_HEAD, W_NAME, Y0 - Y_HEAD - 0.05, [[("Model", DARK, True, False, None)]], size=19)
        for c in range(stage):                     # 第 stage 张显示前 stage 列
            text(s, X_COL + c * W_COL, Y_HEAD, W_COL, Y0 - Y_HEAD - 0.05, [[(COLS[c], DARK, True, False, None)]],
                 size=19, align=PP_ALIGN.CENTER)
        for r, (name, *vals) in enumerate(ROWS):
            y = Y0 + r * RH
            text(s, X_NAME, y, W_NAME, RH, [[(name, DARK, False, False, None)]], size=20)
            for c in range(stage):
                # 不防御一列用常规字，后两列（下降之后）加粗
                text(s, X_COL + c * W_COL, y, W_COL, RH, [[(str(vals[c]), DARK, c > 0, False, None)]], size=24,
                     align=PP_ALIGN.CENTER)
    prs.save(str(OUT))
    print("已生成：", OUT.name, f"（{len(prs.slides)} 张）")


if __name__ == "__main__":
    main()
