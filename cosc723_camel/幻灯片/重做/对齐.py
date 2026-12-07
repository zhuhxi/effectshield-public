#!/usr/bin/env python3
"""
句子对齐：用 Whisper 的逐词时间，测出每段配音里每句话从第几秒开始（字幕、蓝框、遮罩按这个时间切换）。
由 生成视频.py 在配音后调用（Kokoro 和"整张连读"模式需要；逐句合成模式句边界已知，但仍在这里记逐词时间供关键词揭示用）。

11-29 第 12 轮审片后重写（旧版按词数比例找词：配音写法和讲稿词数不同时会错位一个词，例如 "Effect Shield"、
"P L L M"、数字；并且 Whisper 把句首词的开始放在前面停顿的开头，字幕平均早 0.33 秒）：
  1. 讲稿词和 Whisper 词都按 回听检查.norm 统一写法后，用 difflib 逐词对齐，找到每句第一个词对应的 Whisper 词；
  2. 句边界吸附到「上一个词开始 ~ 本句首词结束」这段里最长静音的结束点，再提前 0.1 秒；
  3. 另存每段的逐词时间（视频/词时间.json），视频高亮.json 里遮罩可写 [句号, "关键词"]，在关键词开口前 0.1 秒揭开。

用法：~/miniconda3/bin/python 对齐.py <任务.json>
  任务.json：[{"wav": 路径, "sents": [句子, ...]}, ...]
输出：视频/句边界2.json：{音频文件名: [第 2 句开始秒, ...]}；视频/词时间.json：{音频文件名: [[词, 开始, 结束], ...]}
"""
import difflib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE / "视频" / "句边界3.json"
WORDS = HERE / "视频" / "词时间.json"
LEADIN = 0.10           # 字幕/蓝框比开口提前的量（秒）
sys.path.insert(0, str(HERE))
from 回听检查 import norm  # noqa: E402  统一写法（数字、同音词）


def load(p):
    """读成 16 kHz 单声道 float32（经 ffmpeg 转换，避开 av 版本问题）。"""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768


def onset(a, t0, t1, thr_db=-40, hop=0.01):
    """[t0, t1] 里最长一段静音的结束时刻（即下一句开口）；没有静音就返回 t0。"""
    i0, i1 = int(max(t0, 0) * 16000), int(min(t1, len(a) / 16000) * 16000)
    if i1 - i0 < 320:
        return t0
    fr = int(hop * 16000)
    seg = a[i0:i1][: (i1 - i0) // fr * fr].reshape(-1, fr)
    quiet = 20 * np.log10(np.sqrt((seg ** 2).mean(1)) + 1e-9) < thr_db
    best, run, best_end = 0, 0, None
    for k, q in enumerate(quiet):
        run = run + 1 if q else 0
        if run > best:
            best, best_end = run, k + 1
    return t0 + best_end * hop if best_end else t0


def last_onset(a, t0, t1, thr_db=-40, hop=0.01, min_len=0.08):
    """[t0, t1] 里最后一段 ≥min_len 的静音的结束时刻（第 20 轮审片：取"最长"会挑到上一句里冒号处的停顿）。"""
    i0, i1 = int(max(t0, 0) * 16000), int(min(t1, len(a) / 16000) * 16000)
    fr = int(hop * 16000)
    if i1 - i0 < 2 * fr:
        return t0
    seg = a[i0:i1][: (i1 - i0) // fr * fr].reshape(-1, fr)
    quiet = 20 * np.log10(np.sqrt((seg ** 2).mean(1)) + 1e-9) < thr_db
    last_end, run = None, 0
    for k, q in enumerate(quiet):
        if q:
            run += 1
        else:
            if run * hop >= min_len:
                last_end = k
            run = 0
    return t0 + last_end * hop if last_end is not None else onset(a, t0, t1)


def align(sents, words, a):
    """每句（从第 2 句起）的开始秒。"""
    # 讲稿词（统一写法）及其所属句号
    ref, owner = [], []
    for si, s in enumerate(sents):
        for w in norm(s):
            ref.append(w); owner.append(si)
    # Whisper 词（统一写法后可能拆成多个，记回原词号）
    hyp, hyp_idx = [], []
    for wi, w in enumerate(words):
        for x in norm(w.word):
            hyp.append(x); hyp_idx.append(wi)
    ref2hyp = {}
    for blk in difflib.SequenceMatcher(None, ref, hyp, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            ref2hyp[blk.a + k] = hyp_idx[blk.b + k]
    starts = []
    for si in range(1, len(sents)):
        first = owner.index(si)
        # 本句首词没对上时，往后找本句里第一个对上的词，再往前退一个词的距离
        cand = [ref2hyp[r] for r in range(first, len(ref)) if owner[r] == si and r in ref2hyp]
        if not cand:
            starts.append(starts[-1] if starts else 0.0); continue
        wi = cand[0]
        w_first, w_prev = words[wi], words[max(wi - 1, 0)]
        t = last_onset(a, w_prev.start, w_first.end) - LEADIN
        starts.append(round(max(t, w_prev.start), 3))
    return starts


def main():
    jobs = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    done = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    wt = json.loads(WORDS.read_text(encoding="utf-8")) if WORDS.exists() else {}
    todo = [j for j in jobs if Path(j["wav"]).name not in wt or (len(j["sents"]) > 1 and Path(j["wav"]).name not in done)]
    if todo:
        from faster_whisper import WhisperModel
        m = WhisperModel("large-v3", device="cuda", compute_type="float16")
        for j in todo:
            a = load(j["wav"])
            segs, _ = m.transcribe(a, language="en", word_timestamps=True)
            words = [w for s in segs for w in s.words]
            name = Path(j["wav"]).name
            wt[name] = [[w.word.strip(), round(w.start, 3), round(w.end, 3)] for w in words]
            if len(j["sents"]) > 1:
                done[name] = align(j["sents"], words, a)
        OUT.write_text(json.dumps(done, indent=1), encoding="utf-8")
        WORDS.write_text(json.dumps(wt, ensure_ascii=False), encoding="utf-8")
    print(f"对齐：新算 {len(todo)} 段，共 {len(wt)} 段")


if __name__ == "__main__":
    main()
