#!/usr/bin/env python3
"""
最差句子多录几次、挑最好的一次（11-29）：音质分（SQUIM 估计的 PESQ）最低的句子，另录 take 1..K，
每个候选先用 Whisper 逐词对照（念错的不要），再在念对的里挑 PESQ 最高的，写进 重录.json。
三个环境各做一步（模型分别装在不同环境里），按顺序跑：
  1. kokoro 环境：  挑最好.py prep  [--worst 15 --k 3]   → 视频/挑选/任务.json（候选清单）
  2. IndexTTS 环境：配音_本人声音.py 视频/挑选/任务.json   → 录出候选（进句缓存）
  3. 基础环境：     挑最好.py whisper                     → 视频/挑选/念对.json
  4. kokoro 环境：  挑最好.py pick                        → 更新 重录.json
（一键：bash 挑最好.sh）
"""
import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE / "视频" / "挑选"
CACHE = HERE / "视频" / "本人声音_句缓存"


def wav(ref, take, s):
    return CACHE / (hashlib.md5(f"{ref}|{take}|{s}".encode()).hexdigest()[:12] + ".wav")


def pesq_all(ref, pairs):
    """[(句子, take)] → PESQ 估计值列表（SQUIM，无参考）。"""
    import soundfile as sf
    import torch
    import torchaudio
    from torchaudio.pipelines import SQUIM_OBJECTIVE
    m = SQUIM_OBJECTIVE.get_model().cuda().eval()
    out = []
    for s, tk in pairs:
        w, sr = sf.read(wav(ref, tk, s), dtype="float32")
        x = torchaudio.functional.resample(torch.from_numpy(w)[None], sr, 16000).cuda()
        with torch.no_grad():
            out.append(m(x)[1].item())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["prep", "whisper", "pick"])
    ap.add_argument("--worst", type=int, default=15)
    ap.add_argument("--k", type=int, default=3)
    a = ap.parse_args()
    D.mkdir(parents=True, exist_ok=True)
    job = json.loads((HERE / "视频" / "本人配音任务.json").read_text(encoding="utf-8"))
    ref = job["ref"]
    if a.step == "prep":
        cur = [(s, tk) for sl in job["slides"] for s, tk in zip(sl["sents"], sl["takes"])]
        sc = pesq_all(ref, cur)
        worst = sorted(zip(sc, cur))[:a.worst]
        cands = []
        for p, (s, tk) in worst:
            cands += [(s, t) for t in range(tk, tk + a.k + 1)]       # 现在这次 + 新录 K 次
        # 借用配音脚本：每个候选当成只有一句的"一张"，输出到临时文件（真正要的是句缓存）
        slides = [{"out": str(D / f"c{i:03d}.wav"), "sents": [s], "takes": [t]} for i, (s, t) in enumerate(cands)]
        (D / "任务.json").write_text(json.dumps({"ref": ref, "slides": slides, "bounds_out": str(D / "_b.json")},
                                              ensure_ascii=False), encoding="utf-8")
        (D / "候选.json").write_text(json.dumps(cands, ensure_ascii=False), encoding="utf-8")
        print(f"最差 {len(worst)} 句（PESQ {worst[0][0]:.2f}–{worst[-1][0]:.2f}），候选 {len(cands)} 个")
    elif a.step == "whisper":
        from faster_whisper import WhisperModel
        from 回听检查 import diff, load
        m = WhisperModel("large-v3", device="cuda", compute_type="float16")
        ok = []
        for s, t in json.loads((D / "候选.json").read_text(encoding="utf-8")):
            segs, _ = m.transcribe(load(str(wav(ref, t, s))), language="en", beam_size=5)
            ok.append(not diff(s, " ".join(x.text for x in segs)))
        (D / "念对.json").write_text(json.dumps(ok), encoding="utf-8")
        print(f"念对 {sum(ok)}/{len(ok)}")
    else:
        cands = [tuple(x) for x in json.loads((D / "候选.json").read_text(encoding="utf-8"))]
        ok = json.loads((D / "念对.json").read_text(encoding="utf-8"))
        sc = pesq_all(ref, cands)
        best = {}
        for (s, t), good, p in zip(cands, ok, sc):
            if good and (s not in best or p > best[s][1]):
                best[s] = (t, p)
        rf = HERE / "重录.json"
        d = json.loads(rf.read_text(encoding="utf-8")) if rf.exists() else {"takes": {}}
        gain = []
        for s, (t, p) in best.items():
            old = d["takes"].get(s, 0)
            if t != old:
                p_old = sc[cands.index((s, old))] if (s, old) in cands else float("nan")
                gain.append(p - p_old)
                print(f"  {s[:50]}：take{old} → take{t}（PESQ {p_old:.2f} → {p:.2f}）")
            d["takes"][s] = t
        rf.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"换了 {len(gain)} 句，平均 PESQ +{sum(gain) / max(len(gain), 1):.2f}")


if __name__ == "__main__":
    main()
