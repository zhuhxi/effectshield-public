#!/usr/bin/env python3
"""
挑整张（11-30）：整张连读版（D）每张录几个 take，挑"整张回听念对 + 音质最好"的那个写进 重录.json（键 整张|首句）。
原来 D 每张只有一个 take、念错才重录；逐句版早就有"挑最好"。
  1. 借 配音_本人声音.py 的整张模式把每张录 take 0..N-1（已录过的直接用缓存）；
  2. Whisper 整张回听（不计 the/a），念错的淘汰；
  3. 剩下的用 SQUIM 估 PESQ，取最高；都念错就保留原来的 take。
用法（基础环境）：~/miniconda3/bin/python 挑整张.py [每张几个take=4]
只对默认参考音（refC_enhance.wav）。跑完再 生成视频.py --prosody slide --tag 连读版。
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

N = int(sys.argv[1]) if len(sys.argv) > 1 else 4
REF = "~/voice_tools/test_ref/refC_enhance.wav"
job = json.loads((HERE / "视频" / "本人配音任务.json").read_text(encoding="utf-8"))
rf = HERE / "重录.json"
takes = json.loads(rf.read_text(encoding="utf-8"))["takes"]
tmp = HERE / "视频" / "挑整张"
tmp.mkdir(exist_ok=True)

# 1. 录（整张模式：sents 是字幕单元，slide_take 是种子号）
cand = []
for i, sl in enumerate(job["slides"], 1):
    cur = takes.get(f"整张|{sl['sents'][0]}", 0)
    for t in sorted(set(range(N)) | {cur}):
        hx = hashlib.md5(" ".join(sl["sents"]).encode()).hexdigest()[:8]   # 11-30：文件名带讲稿哈希，改了讲稿不会误用旧录音
        cand.append({"out": str(tmp / f"{i:02d}_{hx}_t{t}.wav"), "sents": sl["sents"], "takes": [0] * len(sl["sents"]),
                     "slide_take": t, "_i": i, "_cur": cur})
todo = [c for c in cand if not Path(c["out"]).exists()]
if todo:
    j = tmp / "任务.json"
    j.write_text(json.dumps({"ref": REF, "mode": "slide", "slides": todo, "bounds_out": str(tmp / "_b.json")},
                            ensure_ascii=False), encoding="utf-8")
    subprocess.run(["~/voice_tools/index-tts/.venv/bin/python", str(HERE / "配音_本人声音.py"), str(j)],
                   cwd="~/voice_tools/index-tts", check=True,
                   env={**os.environ, "HF_HOME": "~/voice_tools/.hfcache"})

# 2. 整张回听
from faster_whisper import WhisperModel  # noqa: E402
m = WhisperModel("large-v3", device="cuda", compute_type="float16")
ok = {}
for c in cand:
    heard = " ".join(s.text for s in m.transcribe(load(c["out"]), language="en", beam_size=5,
                                                   condition_on_previous_text=False)[0])
    bad = [x for x in diff(" ".join(c["sents"]), heard) if x not in ((["the"], ["a"]), (["a"], ["the"]))]   # 11-30：词尾 t 不再放过（"can't" 被听成 "can"，意思反了）
    c["ok"] = not bad
    if bad:
        print(f"  第{c['_i']:02d}张 take{c['slide_take']} 念错：{bad[:3]}")
del m

# 3. 音质（SQUIM，在 Kokoro 环境里算）
pq = subprocess.run(["~/tools/tts_kokoro_venv/bin/python", "-c", """
import sys, json, soundfile as sf, torch, torchaudio
from torchaudio.pipelines import SQUIM_OBJECTIVE
m = SQUIM_OBJECTIVE.get_model().cuda().eval(); out = {}
for f in sys.argv[1:]:
    w, sr = sf.read(f, dtype='float32')
    x = torchaudio.functional.resample(torch.from_numpy(w)[None], sr, 16000).cuda()
    with torch.no_grad():
        out[f] = round(m(x)[1].item(), 3)
print(json.dumps(out))
""", *[c["out"] for c in cand if c["ok"]]], capture_output=True, text=True, check=True).stdout
pesq = json.loads(pq.strip().splitlines()[-1])

d = json.loads(rf.read_text(encoding="utf-8"))
changed = 0
lock = set(d.get("整张锁定", []))                 # 11-30：单句切片复听人工挑过的张（如 plan/plant），不再被 PESQ 覆盖
for i, sl in enumerate(job["slides"], 1):
    if sl["sents"][0] in lock:
        print(f"第{i:02d}张：已锁定，保留 take{d['takes'].get('整张|' + sl['sents'][0], 0)}"); continue
    cs = [c for c in cand if c["_i"] == i and c["ok"]]
    if not cs:
        print(f"第{i:02d}张：{N} 个 take 都念错，保留原来的"); continue
    best = max(cs, key=lambda c: pesq[c["out"]])
    cur = cs[0]["_cur"]
    if best["slide_take"] != cur:
        changed += 1
    d["takes"][f"整张|{sl['sents'][0]}"] = best["slide_take"]
    print(f"第{i:02d}张：take{best['slide_take']}（PESQ {pesq[best['out']]:.2f}；原 take{cur}）")
rf.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"换了 {changed} 张")
