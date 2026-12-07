#!/usr/bin/env python3
"""音质打分：用 torchaudio 的 SQUIM（无参考的语音质量估计：STOI、PESQ、SI-SDR）给每句克隆配音打分，
列出最差的句子；--retake N 把 PESQ 最低的 N 句在 重录.json 里 take 加 1（下次生成时换种子重录）。
用法：~/tools/tts_kokoro_venv/bin/python 音质打分.py [--retake N]
"""
import argparse, hashlib, json
from pathlib import Path
import numpy as np, soundfile as sf, torch, torchaudio
from torchaudio.pipelines import SQUIM_OBJECTIVE

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser(); ap.add_argument("--retake", type=int, default=0); a = ap.parse_args()
job = json.loads((HERE / "视频" / "本人配音任务.json").read_text(encoding="utf-8"))
model = SQUIM_OBJECTIVE.get_model().cuda().eval()
rows = []
for sl in job["slides"]:
    for s, tk in zip(sl["sents"], sl["takes"]):
        f = HERE / "视频" / "本人声音_句缓存" / (hashlib.md5(f"{job['ref']}|{tk}|{s}".encode()).hexdigest()[:12] + ".wav")
        w, sr = sf.read(f, dtype="float32")
        x = torchaudio.functional.resample(torch.from_numpy(w)[None], sr, 16000).cuda()
        with torch.no_grad():
            stoi, pesq, sisdr = (v.item() for v in model(x))
        rows.append((pesq, stoi, sisdr, Path(sl["out"]).name[:2], tk, s))
rows.sort()
p = np.array([r[0] for r in rows]); print(f"PESQ 中位 {np.median(p):.2f}，最低 {p.min():.2f}，最高 {p.max():.2f}")
for r in rows[:8]:
    print(f"  PESQ {r[0]:.2f} STOI {r[1]:.2f} SDR {r[2]:5.1f} | 第{r[3]}段 take{r[4]} | {r[5][:60]}")
if a.retake:
    rf = HERE / "重录.json"
    d = json.loads(rf.read_text(encoding="utf-8")) if rf.exists() else {"takes": {}}
    for r in rows[:a.retake]:
        d["takes"][r[5]] = r[4] + 1
    rf.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"已把最差 {a.retake} 句标记重录")
