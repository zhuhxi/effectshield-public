#!/usr/bin/env python3
"""回听检查：用 Whisper 把每张的配音转回文字，和讲稿逐词对比，列出念错/漏念处（视频每版生成后跑一次）。
用 视频/对齐任务.json 里这次视频实际用到的音频。用法：~/miniconda3/bin/python 回听检查.py"""
import difflib, glob, json, os, re, subprocess
import numpy as np
from faster_whisper import WhisperModel

# 和 Whisper 输出对齐前的统一写法（数字写法、同音词不算错）
SAME = [("1", "one"), ("2", "two"), ("3", "three"), ("0", "zero"), ("clawed", "claude"), ("%", " percent"),
        ("takeaways", "take aways"), ("effect shield", "effectshield"), (".txt", " dot txt"), ("@", " at "),
        ("gmail.com", "gmail dot com"), ("4", "four"), ("open a i", "openai"), ("5", "five"), ("cloud", "claude"), ("i'm", "i am")]


def norm(s):
    s = s.lower()
    for a, b in SAME:
        s = re.sub(rf"\b{a}\b", b, s) if a.isalnum() else s.replace(a, b)
    return re.sub(r"[^a-z0-9 ]", " ", s).split()


def load(p):
    """读音频为 16 kHz 单声道 float32（经 ffmpeg 转换，避开 av 版本问题）。"""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768


def diff(text, heard):
    """原文与转写的逐词差异（只差空格的不算）。"""
    a, b = norm(text), norm(heard)
    d = [(a[i1:i2], b[j1:j2]) for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b).get_opcodes() if op != "equal"]
    return [x for x in d if "".join(x[0]) != "".join(x[1])]


def main():
    texts = [j["text"] for j in json.load(open("视频/对齐任务.json", encoding="utf-8"))]  # 含插入的演示片段
    # 用这次视频实际用到的音频（生成视频.py 写的对齐任务清单；按"最新文件"取会拿错缓存里的旧版本）
    used = [j["wav"] for j in json.load(open("视频/对齐任务.json", encoding="utf-8"))]
    m = WhisperModel("large-v3", device="cuda", compute_type="float16")
    bad = 0
    for i, t in enumerate(texts, 1):
        w = used[i - 1]
        segs, _ = m.transcribe(load(w), language="en", beam_size=5)
        d = diff(t, " ".join(s.text for s in segs))
        if d:
            bad += 1
            print(f"{i:02d}:", "; ".join(f"{' '.join(x)!r}->{' '.join(y)!r}" for x, y in d))
    print("有差异的张数", bad)


if __name__ == "__main__":
    main()
