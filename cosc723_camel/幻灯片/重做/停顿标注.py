#!/usr/bin/env python3
"""
讲稿停顿标注（11-30 存成脚本）：由 讲稿.json 重新生成 讲稿_停顿标注.html 和 ../讲稿_停顿标注.pdf。
  逗号/冒号/分号后 " / "（短停）；So/But/Now/Next/In fact 开头的句子和问句之后 " // "（长停）；数字标红。
样式沿用现有 html 的头部（第一个 <div class='sl'> 之前的部分）。
用法：python3 停顿标注.py
"""
import html
import json
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
H = HERE / "讲稿_停顿标注.html"


def mark(t):
    sents = re.split(r"(?<=[.?!])\s+", t)
    out = []
    for i, s0 in enumerate(sents):
        s = html.escape(s0, quote=False)
        s = re.sub(r"([,:;])\s+(?=\S)", r'\1 <span class="p1">/</span> ', s)       # 短停
        s = re.sub(r"(?<![\w.])(\d+(?:\.\d+)?)(?!\w)", r"<b>\1</b>", s)              # 数字标红
        if i and (re.match(r"(So |So,|But |Now |Next,|In fact,)", s0) or sents[i - 1].endswith("?")):
            s = '<span class="p2">//</span> ' + s                                    # 长停
        out.append(s)
    return " ".join(out)


old = H.read_text(encoding="utf-8")
head = old[: old.index("<div class='sl'>")]
slides = json.loads((HERE / "讲稿.json").read_text(encoding="utf-8"))["slides"]
body = "".join(f"<div class='sl'><div class='h'>Slide {x['no']} · {html.escape(x['page'], quote=False)}</div>"
               f"<p>{mark(x['text'])}</p></div>" for x in slides)
H.write_text(head + body + "</body></html>", encoding="utf-8")
subprocess.run(["google-chrome", "--headless=new", "--no-pdf-header-footer",
                f"--print-to-pdf={HERE.parent / '讲稿_停顿标注.pdf'}", str(H)], capture_output=True)
print("已生成 讲稿_停顿标注.html / ../讲稿_停顿标注.pdf")
