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


def jitter(key, amp):
    """按文字算出的固定小抖动（−amp ~ +amp 秒）：同一句每次生成都一样，但各处停顿不再是同一个长度。
    （11-30 第 24 轮审片：句间 78 处都在 0.38–0.45 s、逗号都≈0.27 s，听起来像机器）"""
    h = int(hashlib.md5(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return (2 * h - 1) * amp


def gap_before(prev, cur):
    """句间停顿（11-29）：问句之后停久一点（让听众想一下）；So/But 开头的转折前也稍长；其余 GAP。
    11-30：前一句很短（≤5 词，如 "But there is a cost."）时和下一句是一个意思，停短些；各处加 ±0.05 s 抖动。"""
    if prev.rstrip().endswith("?"):
        g = 0.65
    elif cur.startswith(("So ", "So,", "But ", "Now ", "Next,", "In fact,")):
        g = 0.5
    elif len(prev.split()) <= 5:
        g = 0.30
    else:
        g = GAP
    return g + jitter(prev + "|" + cur, 0.05)


def tone(sec):
    """停顿处填极轻的底噪（约 −72 dBFS）而不是纯数字零：11-30 审片，句内停顿底噪约 −75 dB，
    句间却是 −120 dB 的纯零，一进一出像硬拼接。"""
    n = max(int(sec * SR), 0)
    rng = np.random.default_rng(n)
    x = rng.standard_normal(n + 8).astype(np.float32)
    x = np.convolve(x, np.ones(8, np.float32) / 8, mode="valid")[:n]     # 稍微去掉高频嘶声
    return x / (np.sqrt((x ** 2).mean()) + 1e-9) * 10 ** (-72 / 20) if n else x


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


MAX_PHRASE = 0.06          # 没有标点处的停顿上限（11-30 第 24 轮审片：0.12 时 "says ‖ 21 ‖ degrees"、"Tags ‖ decide" 听得出断开；
                           # 0.06 仍够塞音闭塞，如 "Co-dex"）
COMMA_MIN = 0.0            # 逗号处不补停顿（补在词内辅音闭塞处会把词切开，如 "Co | dex"）；只保留模型自己的停顿
MAX_INNER = 0.28            # 句子内部（逗号、冒号或模型自己停的）静音最长保留多少秒；11-29 审片：曾有 0.75–0.9 s，比句间还长


def comma_cap(words, ci):
    """11-30 第 24 轮审片：逗号停顿原来一律截到 0.28 s（76 处都≈0.27 s）。按标点分级并加小抖动：
    冒号/分号 ≈0.30 s；列举（逗号后是数字、and/or，或逗号前是数字）≈0.17 s；其他从句逗号 ≈0.24 s。"""
    wd, nx = words[ci], words[ci + 1] if ci + 1 < len(words) else ""
    if wd.endswith((":", ";")):
        cap = 0.30
    elif nx[:1].isdigit() or nx.lower() in ("and", "or") or wd[:1].isdigit():
        cap = 0.17
    else:
        cap = 0.24
    return min(cap + jitter(" ".join(words) + str(ci), 0.03), MAX_INNER)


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


def f0_of(x):
    """一小段声音的基频（Hz，自相关法）；不像浊音（周期性弱）时返回 0。"""
    fr = int(0.04 * SR)
    out = []
    for i in range(0, len(x) - fr, fr // 2):
        y = x[i: i + fr] - x[i: i + fr].mean()
        ac = np.correlate(y, y, "full")[fr - 1:]
        if ac[0] <= 0:
            continue
        ac = ac / ac[0]
        lo, hi = int(SR / 600), int(SR / 60)
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] > 0.5:
            out.append(SR / k)
    return float(np.median(out)) if out else 0.0


def cut_squeak(w):
    """11-30 第 26 轮审片：句尾隔一小段静音（≥30 ms）冒出一个短（≤0.18 s）而尖（基频 >1.8 倍全句、>280 Hz）的声块，
    如 "trusted?" 后 435 Hz 的"吱"，Whisper 还会听成多一个词。把它和之后的杂声一起切掉。
    词尾爆破音（attacked 的 -t）是噪声、没有周期性，f0_of 返回 0，不会被切。"""
    rs, fr = runs(w, -42)
    vs = [r for r in rs if r[0]]
    if len(vs) < 3:
        return w
    body = np.concatenate([w[a * fr: b * fr] for _, a, b in vs[:-2]])
    med = f0_of(body[:: max(1, len(body) // (SR * 3))] if len(body) > SR * 3 else body) or 130.0
    # 只看最后一个声块（试过往前看两个：会把 "the data" 整个切掉）
    _, a, b = vs[-1]
    gap = (a - vs[-2][2]) * fr / SR
    if (b - a) * fr / SR <= 0.16 and gap >= 0.03:
        f = f0_of(w[a * fr: b * fr])
        if f > max(2.2 * med, 320):
            return w[: vs[-2][2] * fr + int(0.03 * SR)]
    return w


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
    if blobs:
        w = cut_squeak(w)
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
                ops[best] = min(max((rs[best][2] - rs[best][1]) * fr / SR, COMMA_MIN), comma_cap(words, ci))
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


MAX_SPS = 4.5                # 11-30：说话时间内每秒最多音节数（第 25 轮实测全片 4.09±0.44）
MIN_SPS = 3.8                # 11-30 第 25 轮审片：也有太慢的句子（3.2 音节/秒，"two ‖ parts ‖ are" 拖长），夹在快句中间忽快忽慢
MAX_SPEEDUP = 1.25           # 加快最多 25%（第 25 轮：1.15 时最慢的句子仍比邻句慢 30–40%）
LEVEL_DB = -20.0             # 每句有声部分的目标响度（dBFS），各句最多拉 ±3 dB（第 25 轮：演示段首句比邻句响 2.4 dB）


def _num_words(n):
    """整数 → 英文读法（只用来数音节，够用即可）。"""
    ones = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen " \
           "seventeen eighteen nineteen".split()
    tens = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
    if n < 20:
        return [ones[n]]
    if n < 100:
        return [tens[n // 10]] + ([ones[n % 10]] if n % 10 else [])
    if n < 1000:
        return [ones[n // 100], "hundred"] + (_num_words(n % 100) if n % 100 else [])
    return _num_words(n // 1000) + ["thousand"] + (_num_words(n % 1000) if n % 1000 else [])


def syllables(text):
    """估计一句话的音节数：数字先展开成读法，单个大写字母（P L L M）算 1 个，其余按元音组数。"""
    total = 0
    for t in re.findall(r"\d+(?:\.\d+)?|[A-Za-z']+", text):
        if t[0].isdigit():
            a, _, b = t.partition(".")
            ws = _num_words(int(a)) + (["point"] + [_num_words(int(c))[0] for c in b] if b else [])
        else:
            ws = [t]
        for x in ws:
            if len(x) == 1 and x.isupper():
                total += 3 if x == "W" else 1
                continue
            x = x.lower().rstrip("'s")
            k = len(re.findall(r"[aeiouy]+", x))
            if x.endswith("e") and not x.endswith(("le", "ee")) and k > 1:
                k -= 1
            total += max(k, 1)
    return total


def fill_zeros(w, min_len=0.01):
    """11-30 第 25 轮审片：还有 41 处句内停顿是纯数字零（−120 dB，其余 −69 dB 底噪），一进一出像断电；
    把 ≥10 ms 的全零段换成同样的极轻底噪。"""
    z = np.abs(w) < 1e-7
    if not z.any():
        return w
    w = w.copy()
    d = np.diff(np.concatenate([[0], z.astype(np.int8), [0]]))
    for a, b in zip(np.where(d == 1)[0], np.where(d == -1)[0]):
        if b - a >= int(min_len * SR):
            w[a:b] = tone((b - a + 1) / SR)[: b - a]          # +1 样点防浮点取整少一个
    return w


def level(w):
    """把一句有声部分的 RMS 拉向 LEVEL_DB，最多 ±3 dB（只改整句增益，不压缩）。"""
    rs, fr = runs(w, -45)
    v = np.concatenate([w[a * fr: b * fr] for on, a, b in rs if on] or [w])
    db = 20 * np.log10(np.sqrt((v ** 2).mean()) + 1e-9)
    g = float(np.clip(LEVEL_DB - db, -3, 3))
    return w * 10 ** (g / 20)


def slow_arr(w, words, text=None):
    """太快就用 atempo（不变调）放慢到 MAX_WPM。逐句做（11-29 审片：整段拼好再放慢会把句间停顿也压短）。
    11-30 第 24 轮审片：只按词数算时 "all 162 still worked" 这类带数字的句子（162 读成 4 个音节）没被放慢，
    比相邻句快 40–60%；现在词数和音节数两个上限取更严的那个。"""
    dur = len(w) / SR
    rate = words / dur * 60 / MAX_WPM            # rate = 当前速度 / 目标速度：>1 要放慢；<1 要加快（atempo = 1/rate）
    if text:
        # 11-30 第 25 轮：音节速度按"说话时间"算（去掉 ≥0.12 s 的停顿，和听感一致），夹在 MIN_SPS ~ MAX_SPS 之间
        rs, fr = runs(w, -45)
        talk = dur - sum((b - a) * fr / SR for v, a, b in rs if not v and (b - a) * fr / SR >= 0.12)
        sps = syllables(text) / max(talk, 0.3)
        if sps > MAX_SPS:
            rate = max(rate, sps / MAX_SPS)
        elif sps < MIN_SPS and rate <= 1:
            rate = 1 / min(MIN_SPS / sps, MAX_SPEEDUP)
    if 1 >= rate > 1 / MAX_SPEEDUP and not (text and sps < MIN_SPS):
        return w
    if abs(rate - 1) < 0.02:
        return w
    wpm = MAX_WPM * rate            # 下面 atempo=MAX_WPM/wpm = 1/rate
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
        # 11-30：原来这里从 raw（未压停顿的录音）放慢，cap_all 的结果被丢掉了；改成从压过停顿的 w 放慢
        capped = CACHE / f"_cap_{os.getpid()}.wav"
        sf.write(capped, w, SR)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(capped), "-af", f"atempo={TARGET_WPM / wpm:.4f}",
                        sl["out"]], check=True)
        capped.unlink()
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
                    ws.append(tone(gap_before(pv, x)))
                # 先去杂声并整理停顿 → 放慢 → 放慢会把停顿拉长，再整理一次（不再去杂声，免得删掉短词）
                ws.append(fill_zeros(level(clean(slow_arr(clean(w1, text=x), len(x.split()), x), blobs=False, text=x))))
                pv = x
            w = np.concatenate(ws)
            if parts:
                g = gap_before(prev, s)
                parts.append(tone(g)); t += int(g * SR) / SR
            starts.append(round(t, 3))
            parts.append(w); t += len(w) / SR
            prev = s
        sf.write(sl["out"], np.concatenate(parts), SR)
        bounds[Path(sl["out"]).name] = starts[1:]      # 第 2 句起的开始秒（与 对齐.py 的格式相同）
    Path(job["bounds_out"]).write_text(json.dumps(bounds, indent=1), encoding="utf-8")
    print(f"配音完成：{len(job['slides'])} 张")


if __name__ == "__main__":
    main()
