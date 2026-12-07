#!/usr/bin/env python3
"""
挑语调（11-30 第 26 轮审片）：按音高挑 take。
  - 问句（q）：要结尾上扬（审片：4 个是非问句结尾全是降调）——在念对、没尖声的 take 里挑 rise 最大的；
  - 普通句（c）：要没有尖声/破音（审片："trusted?" 后冒出 435 Hz 尖声、"scores." 突然翻八度）——挑念对、无尖声、编号最小的。
单独回听用 Whisper；整张回听仍由 一键生成.sh 做。
用法（基础环境）：~/miniconda3/bin/python 挑语调.py <q|c> <句中关键字> [起始take=0] [个数=10]
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from 回听检查 import diff, load  # noqa: E402

kind, word = sys.argv[1], sys.argv[2]
a = int(sys.argv[3]) if len(sys.argv) > 3 else 0
n = int(sys.argv[4]) if len(sys.argv) > 4 else 10
job = json.loads((HERE / "视频" / "本人配音任务.json").read_text(encoding="utf-8"))
ref = job["ref"]
key = next(x for sl in job["slides"] for x in sl["sents"] if word in x)
print("句子：", key)
tmp = HERE / "视频" / "挑选"
tmp.mkdir(exist_ok=True)
# 借 配音_本人声音.py 录各个 take（原始录音写进句缓存：md5(ref|take|句子)）
cand = {"ref": ref, "bounds_out": str(tmp / "_b.json"),
        "slides": [{"out": str(tmp / f"_tone{t}.wav"), "sents": [key], "takes": [t]} for t in range(a, a + n)]}
(tmp / "语调.json").write_text(json.dumps(cand, ensure_ascii=False), encoding="utf-8")
subprocess.run(["~/voice_tools/index-tts/.venv/bin/python", str(HERE / "配音_本人声音.py"),
                str(tmp / "语调.json")], cwd="~/voice_tools/index-tts", capture_output=True,
               env={**os.environ, "HF_HOME": "~/voice_tools/.hfcache"}, check=True)
f = lambda t: HERE / "视频" / "本人声音_句缓存" / (hashlib.md5(f"{ref}|{t}|{key}".encode()).hexdigest()[:12] + ".wav")
# 音高（rvc 环境里的 Praat）
out = subprocess.run(["~/miniconda3/envs/rvc/bin/python", str(HERE / "音高测量.py"),
                      *[str(f(t)) for t in range(a, a + n)]], capture_output=True, text=True, check=True).stdout
pitch = [json.loads(x) for x in out.splitlines()]
from faster_whisper import WhisperModel  # noqa: E402
m = WhisperModel("large-v3", device="cuda", compute_type="float16")
ok = []
for t, p in zip(range(a, a + n), pitch):
    d = [x for x in diff(key, " ".join(s.text for s in m.transcribe(load(str(f(t))), language="en", beam_size=5)[0]))
         if x != (["the"], ["a"])]
    print(f"take {t}: 上扬 {p['rise']:+.1f} 半音，尖声 {p['squeak']:.2f} s，", "念对" if not d else d)
    # 尖声只在普通句里卡；问句结尾常是 this?/-ed? 的 s 擦音，Praat 会误报成 450 Hz"尖声"（11-30 核实：频谱重心约 3.5 kHz）
    if not d and (kind == "q" or p["squeak"] < 0.05):
        ok.append((t, p["rise"]))
if not ok:
    sys.exit("都不合格，换个说法或多录几次")
best = max(ok, key=lambda x: x[1])[0] if kind == "q" else ok[0][0]
rf = HERE / "重录.json"
d = json.loads(rf.read_text(encoding="utf-8"))
d["takes"][key if ref.endswith("refC_enhance.wav") else f"{Path(ref).name}|{key}"] = best
rf.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
print("已选用 take", best)
