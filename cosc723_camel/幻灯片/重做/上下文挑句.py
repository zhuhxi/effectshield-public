#!/usr/bin/env python3
"""
上下文挑句（11-29）：某句已到重录上限、或单独听没问题但放进整张里被听错时用。
录这一句的第 a..b 次，每次既单独回听、又放回整张里回听，取第一个两种都对的 take 写进 重录.json。
用法（在基础环境里跑；会调 IndexTTS 环境录音）：
  ~/miniconda3/bin/python 上下文挑句.py <段号(1 起，含演示)> <句中关键字> [起始take=5] [个数=6]
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from 回听检查 import diff, load  # noqa: E402

seg, word = int(sys.argv[1]), sys.argv[2]
a = int(sys.argv[3]) if len(sys.argv) > 3 else 5
n = int(sys.argv[4]) if len(sys.argv) > 4 else 6
job = json.loads((HERE / "视频" / "本人配音任务.json").read_text(encoding="utf-8"))
sl, ref = job["slides"][seg - 1], job["ref"]
key = next(x for x in sl["sents"] if word in x)
ki = sl["sents"].index(key)
print("句子：", key)
tmpdir = HERE / "视频" / "挑选"
tmpdir.mkdir(exist_ok=True)
cand = {"ref": ref, "bounds_out": str(tmpdir / "_b.json"),
        "slides": [{"out": str(tmpdir / f"_ctx{t}.wav"), "sents": [key], "takes": [t]} for t in range(a, a + n)]}
(tmpdir / "上下文.json").write_text(json.dumps(cand, ensure_ascii=False), encoding="utf-8")
subprocess.run(["~/voice_tools/index-tts/.venv/bin/python", str(HERE / "配音_本人声音.py"),
                str(tmpdir / "上下文.json")], cwd="~/voice_tools/index-tts", capture_output=True,
               env={**os.environ, "HF_HOME": "~/voice_tools/.hfcache"}, check=True)
from faster_whisper import WhisperModel  # noqa: E402
m = WhisperModel("large-v3", device="cuda", compute_type="float16")
f = lambda s, t: HERE / "视频" / "本人声音_句缓存" / (hashlib.md5(f"{ref}|{t}|{s}".encode()).hexdigest()[:12] + ".wav")
full = " ".join(sl["sents"])
for t in range(a, a + n):
    parts = []
    for i, (s, tk) in enumerate(zip(sl["sents"], sl["takes"])):
        parts += [load(str(f(s, t if i == ki else tk))), np.zeros(6400, np.float32)]
    d1 = diff(full, " ".join(x.text for x in m.transcribe(np.concatenate(parts), language="en", beam_size=5)[0]))
    d2 = diff(key, " ".join(x.text for x in m.transcribe(load(str(f(key, t))), language="en", beam_size=5)[0]))
    bad = [x for x in d1 + d2 if x != (["the"], ["a"])]
    print(f"take {t}：", "通过" if not bad else bad)
    if not bad:
        rf = HERE / "重录.json"
        d = json.loads(rf.read_text(encoding="utf-8"))
        d["takes"][key if ref.endswith("refC_enhance.wav") else f"{Path(ref).name}|{key}"] = t
        rf.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        print("已选用 take", t)
        break
else:
    print("都没通过，换个说法或再多录几次")
