#!/usr/bin/env python3
"""
用 IndexTTS2 克隆用户本人的声音念英文讲稿（用户 11-29：要纯英文、用我自己的声音）。
在 IndexTTS2 自己的环境里运行，由 生成视频.py 调用：
  cd ~/voice_tools/index-tts
  CUDA_VISIBLE_DEVICES=1 .venv/bin/python <本文件> <任务.json>
任务.json：{"ref": 参考音, "slides": [{"out": 输出 wav, "sents": [句子, ...], "takes": [每句第几次录, ...]}, ...]}
做法：逐句合成（长段落一次合成容易越说越快、吞词）→ 去掉首尾静音 → 句间留固定停顿 → 拼成一张的音频；
同时写出每句开始的秒数（句边界），字幕和蓝框直接用，不必再用 Whisper 对齐。
每句按 (参考音, 第几次录, 文字) 缓存：改一句只重录这一句；某句念得不好，把它的 take 加 1 就换一次随机重录。
"""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 22050                    # IndexTTS2 输出采样率
GAP = 0.38                    # 句间停顿（秒）
MAX_WPM = 170                 # 11-29：个别句子克隆后 220–266 词/分钟，太快；超过的句子保持音高放慢到这个速度


def gap_before(prev, cur):
    """句间停顿（11-29）：问句之后停久一点（让听众想一下）；So/But 开头的转折前也稍长；其余 GAP。"""
    if prev.rstrip().endswith("?"):
        return 0.65
    if cur.startswith(("So ", "So,", "But ", "Now ", "Next,", "In fact,")):
        return 0.5
    return GAP


def slow_to(f, words):
    """句子太快就用 ffmpeg atempo（不变调）放慢到 MAX_WPM，结果另存一份缓存。"""
    w, _ = sf.read(f, dtype="float32")
    wpm = words / (len(w) / SR) * 60
    if wpm <= MAX_WPM:
        return w
    g = f.with_name(f.stem + f"_slow{MAX_WPM}.wav")
    if not g.exists():
        import subprocess
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-af", f"atempo={MAX_WPM / wpm:.4f}", str(g)],
                       check=True)
    w, _ = sf.read(g, dtype="float32")
    return w
CACHE = Path(__file__).resolve().parent / "视频" / "本人声音_句缓存"


MAX_PHRASE = 0.12          # 没有标点处的停顿上限
COMMA_MIN = 0.0            # 逗号处不补停顿（补在词内辅音闭塞处会把词切开，如 "Co | dex"）；只保留模型自己的停顿
MAX_INNER = 0.28            # 句子内部（逗号、冒号或模型自己停的）静音最长保留多少秒；11-29 审片：曾有 0.75–0.9 s，比句间还长


def runs(w, thr_db, hop=0.01):
    """按 10 ms 帧给出 [是否有声, 起帧, 止帧] 的连续段。"""
    fr = int(hop * SR); n = len(w) // fr
    rms = np.sqrt((w[: n * fr].reshape(n, fr) ** 2).mean(axis=1) + 1e-12)
    v = 20 * np.log10(rms) > thr_db
    out, k = [], 0
    while k < n:
        j = k
        while j < n and v[j] == v[k]:
            j += 1
        out.append([bool(v[k]), k, j]); k = j
    return out, fr


def clean(w, blobs=True, text=None):
    """11-29 审片：(1) 去掉首尾孤立的短声块（<80 ms、和正文隔着 ≥120 ms 静音，如结尾的"噗"声）；
    (2) 句内超过 MAX_INNER 的静音压到 MAX_INNER（保留两端各一半，过渡自然）。"""
    rs, fr = runs(w, -42)
    voiced = [r for r in rs if r[0]]
    if blobs and len(voiced) >= 2:            # 只对原始录音做（放慢后再做会把短词如 "But" 当杂声删掉）
        last, prev_gap = voiced[-1], None
        if (last[2] - last[1]) * fr < 0.08 * SR and (last[1] - voiced[-2][2]) * fr >= 0.12 * SR:
            w = w[: voiced[-2][2] * fr + int(0.03 * SR)]
        first = voiced[0]
        if (first[2] - first[1]) * fr < 0.08 * SR and (voiced[1][1] - first[2]) * fr >= 0.12 * SR:
            w = w[max(0, voiced[1][1] * fr - int(0.03 * SR)):]
    rs, fr = runs(w, -45)          # −45 dB（试过 −40：轻声的 "But"、词尾 -ed 会被当成停顿切掉）
    # 11-29 审片：停顿分级——逗号/冒号处留 0.22–0.28 s，其他地方（短语中间）最多 0.12 s。
    # 逗号处的停顿按位置找（第 18 轮审片：按"最长"挑会挑到短语中间，如 "and the authors ‖ state both"）：
    # 按逗号前的字数占比估计它在有声段里的时刻，取离它最近的停顿；模型在逗号处几乎没停时，就在那里补足停顿。
    inner = [i for i, (v, a, b) in enumerate(rs) if not v and 0 < i < len(rs) - 1]
    ops = {}                                       # 段号 → 新的停顿长度（秒）
    if text is not None and inner:
        vs = [r for r in rs if r[0]]
        t0, t1 = vs[0][1] * fr, vs[-1][2] * fr     # 有声范围（采样点）
        words = text.split()
        total = sum(len(x) + 1 for x in words)
        used = set()
        for ci, wd in enumerate(words[:-1]):
            if not wd.endswith((",", ":", ";")):
                continue
            frac = sum(len(x) + 1 for x in words[: ci + 1]) / total
            tgt = t0 + frac * (t1 - t0)
            cand = [i for i in inner if i not in used]
            if not cand:
                break
            best = min(cand, key=lambda i: abs((rs[i][1] + rs[i][2]) / 2 * fr - tgt))
            if abs((rs[best][1] + rs[best][2]) / 2 * fr - tgt) < 0.2 * (t1 - t0):
                used.add(best)
                ops[best] = min(max((rs[best][2] - rs[best][1]) * fr / SR, COMMA_MIN), MAX_INNER)
    for i in inner:
        if i not in ops:
            ops[i] = min((rs[i][2] - rs[i][1]) * fr / SR, MAX_PHRASE if text is not None else MAX_INNER)
    keep, cur = [], 0
    for i, (v, a, b) in enumerate(rs):
        if i not in ops:
            continue
        old = (b - a) * fr
        new_n = int(ops[i] * SR)
        if new_n < old:                            # 压短：开头留 65%（词尾轻的爆破音如 attacked 的 -t 在这里）
            head = int(new_n * 0.65)
            keep.append(w[cur: a * fr + head]); cur = b * fr - (new_n - head)
        elif new_n > old:                          # 补足：在停顿正中插入静音
            mid = (a + b) // 2 * fr
            keep.append(w[cur: mid]); keep.append(np.zeros(new_n - old, np.float32)); cur = mid
    keep.append(w[cur:])
    return np.concatenate(keep)


def slow_arr(w, words):
    """太快就用 atempo（不变调）放慢到 MAX_WPM。逐句做（11-29 审片：整段拼好再放慢会把句间停顿也压短）。"""
    wpm = words / (len(w) / SR) * 60
    if wpm <= MAX_WPM:
        return w
    import subprocess
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                        "-af", f"atempo={MAX_WPM / wpm:.4f}", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"],
                       input=w.astype(np.float32).tobytes(), capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).copy()


def trim(w, thr_db=-42, pad=0.03):
    """去掉首尾低于阈值的静音，各留 pad 秒余量。"""
    if w.ndim > 1:
        w = w.mean(axis=1)
    fr = int(0.01 * SR)
    n = len(w) // fr
    rms = np.sqrt((w[: n * fr].reshape(n, fr) ** 2).mean(axis=1) + 1e-12)
    on = np.where(20 * np.log10(rms) > thr_db)[0]
    if len(on) == 0:
        return w
    a = max(0, on[0] * fr - int(pad * SR))
    b = min(len(w), (on[-1] + 1) * fr + int(pad * SR))
    return w[a:b]


TARGET_WPM = 150             # 整张连读后整体放慢到的语速（模型连读约 190 词/分，太快）


SLIDE_MAX_PAUSE = 0.5      # 整张连读模式下任何停顿的上限（秒）


def cap_all(w, cap):
    """把所有超过 cap 的静音（−45 dB）压到 cap，开头留 65%（保住词尾轻辅音）。"""
    rs, fr = runs(w, -45)
    keep, cur = [], 0
    for i, (v, a, b) in enumerate(rs):
        if not v and 0 < i < len(rs) - 1 and (b - a) * fr > cap * SR:
            head = int(cap * SR * 0.65)
            keep.append(w[cur: a * fr + head]); cur = b * fr - (int(cap * SR) - head)
    keep.append(w[cur:])
    return np.concatenate(keep)


def slide_mode(tts, ref, sl):
    """整张讲稿一次合成（句间语调自然衔接、停顿由模型决定），再整体均匀放慢到 TARGET_WPM（只放慢不加快）。
    句边界不在这里算，由 生成视频.py 调 对齐.py 用 Whisper 实测。返回（可能新加载的）模型。"""
    import subprocess
    text = " ".join(sl["sents"])
    take = sl.get("slide_take", 0)
    h = hashlib.md5(f"slide|{ref}|{take}|{text}".encode()).hexdigest()[:12]
    raw = CACHE / f"整张_{h}.wav"
    if not raw.exists():
        if tts is None:
            from indextts.infer_v2 import IndexTTS2
            tts = IndexTTS2(cfg_path="checkpoints/config.yaml", model_dir="checkpoints", use_fp16=True,
                            use_cuda_kernel=False, use_deepspeed=False, use_qwen_emo=False)
        import torch
        torch.manual_seed(1000 * take + 7)
        tmp = CACHE / f"_tmp_{os.getpid()}.wav"
        tts.infer(spk_audio_prompt=ref, text=text, output_path=str(tmp), verbose=False, max_text_tokens_per_segment=400)
        w, sr = sf.read(tmp, dtype="float32"); assert sr == SR, sr
        sf.write(raw, trim(w), SR); tmp.unlink()
        print(f"  整张录 {Path(sl['out']).name[:2]}（{len(text.split())} 词）", flush=True)
    w, _ = sf.read(raw, dtype="float32")
    w = cap_all(w, SLIDE_MAX_PAUSE)                 # 第 20 轮审片：连读时模型偶尔停 0.7–0.8 s（比句间还长）
    wpm = len(text.split()) / (len(w) / SR) * 60
    if wpm > TARGET_WPM:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", f"atempo={TARGET_WPM / wpm:.4f}",
                        sl["out"]], check=True)
    else:
        sf.write(sl["out"], w, SR)
    return tts


def synth(tts, ref, take, x, sl):
    """录一个真句子（按 参考音|第几次|句子 缓存），返回（模型, 去掉首尾静音的波形）。"""
    pf = CACHE / ("句_" + hashlib.md5(f"{ref}|{take}|{x}".encode()).hexdigest()[:12] + ".wav")
    if not pf.exists():
        if tts is None:                                # 只有需要新录时才加载模型
            from indextts.infer_v2 import IndexTTS2
            tts = IndexTTS2(cfg_path="checkpoints/config.yaml", model_dir="checkpoints", use_fp16=True,
                            use_cuda_kernel=False, use_deepspeed=False, use_qwen_emo=False)
        import torch
        torch.manual_seed(1000 * take + 7)             # 第几次录 → 固定随机种子，可复现
        tmp = CACHE / f"_tmp_{os.getpid()}.wav"
        tts.infer(spk_audio_prompt=ref, text=x, output_path=str(tmp), verbose=False)
        w, sr = sf.read(tmp, dtype="float32")
        assert sr == SR, sr
        sf.write(pf, trim(w), SR)
        tmp.unlink()
        print(f"  录 {Path(sl['out']).name[:2]}：{x[:50]}", flush=True)
    w, _ = sf.read(pf, dtype="float32")
    return tts, w


def main():
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    ref = job["ref"]
    CACHE.mkdir(parents=True, exist_ok=True)
    tts = None
    bounds = {}
    for sl in job["slides"]:
        if job.get("mode") == "slide":                 # 整张连读（11-29 用户：逐句拼接的停顿"有点人机"）
            tts = slide_mode(tts, ref, sl)
            continue
        parts, starts, t, prev = [], [], 0.0, ""
        for s, take in zip(sl["sents"], sl["takes"]):
            h = hashlib.md5(f"{ref}|{take}|{s}".encode()).hexdigest()[:12]
            f = CACHE / f"{h}.wav"
            # 11-29（用户：分词有点人机）：字幕单元里的每个真句子分开录（模型不再自己决定两句间停在哪），
            # 每句先去孤立杂声、压短句内长停顿、必要时放慢，再按句型停顿拼起来。f 存原始录音拼接（回听、打分用）。
            pieces = [x for x in re.split(r"(?<=[.?!])\s+", s) if x.strip()]
            raws = []
            if len(pieces) == 1 and f.exists():
                raws = [sf.read(f, dtype="float32")[0]]      # 以前单句单元的录音（已逐句核对过的 take）
            else:
                for x in pieces:
                    tts, w1 = synth(tts, ref, take, x, sl); raws.append(w1)
            if not f.exists():
                sf.write(f, np.concatenate(raws), SR)
            ws, pv = [], ""
            for x, w1 in zip(pieces, raws):
                if ws:
                    ws.append(np.zeros(int(gap_before(pv, x) * SR), np.float32))
                # 先去杂声并整理停顿 → 放慢 → 放慢会把停顿拉长，再整理一次（不再去杂声，免得删掉短词）
                ws.append(clean(slow_arr(clean(w1, text=x), len(x.split())), blobs=False, text=x))
                pv = x
            w = np.concatenate(ws)
            if parts:
                g = gap_before(prev, s)
                parts.append(np.zeros(int(g * SR), np.float32)); t += g
            starts.append(round(t, 3))
            parts.append(w); t += len(w) / SR
            prev = s
        sf.write(sl["out"], np.concatenate(parts), SR)
        bounds[Path(sl["out"]).name] = starts[1:]      # 第 2 句起的开始秒（与 对齐.py 的格式相同）
    Path(job["bounds_out"]).write_text(json.dumps(bounds, indent=1), encoding="utf-8")
    print(f"配音完成：{len(job['slides'])} 张")


if __name__ == "__main__":
    main()
