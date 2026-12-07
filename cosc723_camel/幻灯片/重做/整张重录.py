#!/usr/bin/env python3
"""整张连读模式的回听重录（11-29）：读 回听检查.py 的输出（stdin），有真实差异的张把「整张|首句」的 take 加 1。
不算差异：the/a。用法：python 回听检查.py | python 整张重录.py"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
job = json.loads((HERE / "视频" / "本人配音任务.json").read_text(encoding="utf-8"))
rf = HERE / "重录.json"
d = json.loads(rf.read_text(encoding="utf-8"))
n = 0
for line in sys.stdin:
    m = re.match(r"^(\d+): (.*)", line.strip())
    if not m:
        continue
    diffs = [x for x in m.group(2).split("; ") if x != "'the'->'a'"]
    if not diffs:
        continue
    sl = job["slides"][int(m.group(1)) - 1]
    key = f"整张|{sl['sents'][0]}"
    if not job["ref"].endswith("refC_enhance.wav"):      # 11-30：慢参考音版用自己的键（与 生成视频.py 一致）
        key = f"{Path(job['ref']).name}|{key}"
    if d["takes"].get(key, 0) >= int(__import__("os").environ.get("MAX_TAKE", 4)):
        print("  已到上限：", m.group(1), diffs); continue
    d["takes"][key] = d["takes"].get(key, 0) + 1; n += 1
    print("  重录第", m.group(1), "段：", "; ".join(diffs))
rf.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"要整张重录 {n} 段")
