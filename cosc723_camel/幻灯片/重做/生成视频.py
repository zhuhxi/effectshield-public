#!/usr/bin/env python3
"""
把重做版 PPT + 讲稿.json 合成讲解视频（用户 11-28：做这个分享的讲解视频，不断优化）。
步骤：
  1. 跑 合成完整版.py，得到最新的 36 张 PPT（讲稿已写进备注）
  2. PPT → PDF → 每张 1920×1080 PNG
  3. 每张讲稿用本地 Kokoro 语音模型配音（不把文字发到外部服务；按文字内容缓存，改哪张只重配哪张）
  4. 每张图片 + 语音 → 一段视频（前后留白），再拼接成整片
  5. 按句子估计时间生成 SRT 字幕，作为可开关的软字幕封进 MP4，同时单独存一份 .srt
环境：Kokoro 装在 ~/tools/tts_kokoro_venv（继承 deeplearning 环境的 torch）。

用法：~/tools/tts_kokoro_venv/bin/python 生成视频.py [--voice af_heart] [--speed 1.0] [--tag v1]
输出：上一级目录 CaMeL_讲解视频_<tag>.mp4 和 .srt；中间文件在 视频/
"""
import argparse
import hashlib
import math
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE / "视频"
PPTX = HERE.parent / "CaMeL_COSC723_HongxiZhu_重做版.pptx"
SR = 24000                 # Kokoro 输出采样率
LEAD, TAIL = 0.35, 0.65
# 11-29（用户：间隔有点人机）：换页停顿按讲稿结构变——同一页的下一步（逐步出现）停得短，换新一页话题停得长
TAIL_SAME, TAIL_NEW = 0.35, 0.85
TAILS = []         # 每段结尾留白（main 里按页算好）；空则全用 TAIL
XFADE = 0.3                # 翻页淡入时长（秒），短于 LEAD    # 每张开头、结尾留白（秒）：翻页后先停一下，说完再停一下
# 只用于配音的读法替换（字幕仍显示原文）。v1 用 Whisper 回听发现 "CaMeL" 被念成 "kami-el"，改成按 camel 念
PRON = {"CaMeL": "Camel", "OpenAI": "Open A I", "P-LLM": "P L L M", "Q-LLM": "Q L L M", "EffectShield": "Effect Shield"}   # 11-29：Claude 本人声音怎么拼都被 Whisper 听成 cloud（口音），接受


# 只用于字幕显示的写法（讲稿里为了配音写成念法，字幕改回书面写法）
WRITTEN = {"confidential dot txt": "confidential.txt", "attacker at gmail dot com": "attacker@gmail.com"}


def written(t):
    for k, v in WRITTEN.items():
        t = t.replace(k, v)
    return t


def spoken(t):
    for k, v in PRON.items():
        t = t.replace(k, v)
    return t


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode:
        sys.exit(f"命令失败：{' '.join(map(str, cmd))[:200]}\n{r.stderr[-800:]}")
    return r


def render_slides():
    """PPT → PDF → 1920×1080 PNG（每次重新渲染，保证和 PPT 一致）。"""
    img = WORK / "图"
    img.mkdir(parents=True, exist_ok=True)
    for f in img.glob("*.png"):
        f.unlink()
    run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(WORK), str(PPTX)])
    run(["pdftoppm", "-png", "-scale-to-x", "1920", "-scale-to-y", "1080", str(WORK / (PPTX.stem + ".pdf")),
         str(img / "s")])
    return sorted(img.glob("s-*.png"))


def tts_all(texts, voice, speed):
    """逐张配音；文件名带"声音+语速+文字"的哈希，文字没改就直接用缓存。"""
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline
    pipe = None
    aud = WORK / "音"
    aud.mkdir(parents=True, exist_ok=True)
    out = []
    for i, t in enumerate(texts, 1):
        t = spoken(t)
        h = hashlib.md5(f"{voice}|{speed}|{t}".encode()).hexdigest()[:10]
        f = aud / f"{i:02d}_{h}.wav"
        if not f.exists():
            if pipe is None:
                pipe = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")   # 美式英语
            chunks = [a.cpu().numpy() if hasattr(a, "cpu") else np.asarray(a)
                      for _, _, a in pipe(t, voice=voice, speed=speed)]
            sf.write(f, np.concatenate(chunks), SR)
            print(f"  配音 {i:02d}（{len(t.split())} 词）")
        out.append(f)
    return out


# 用户本人的声音（IndexTTS2 克隆）：参考音默认用 11 月残差视频里选定的那段
INDEX_DIR = "~/voice_tools/index-tts"
REF_SELF = "~/voice_tools/test_ref/refC_enhance.wav"


PROC = "p16"   # 配音后处理版本（改了 配音_本人声音.py 的拼接/去杂声/压停顿就改这里，文件名随之变，逐词时间会重算）


def tts_self(texts, ref, mode="sentence"):
    """逐句用本人声音配音（在 IndexTTS2 环境里跑 配音_本人声音.py），返回每张的 wav；句边界直接写进 BOUND。
    某句念得不好：在 重录.json 里给这句（配音用的写法）记一个更大的 take 号，重跑就只重录这一句。"""
    aud = WORK / "音_本人"
    aud.mkdir(parents=True, exist_ok=True)
    rf = HERE / "重录.json"
    retake = json.loads(rf.read_text(encoding="utf-8"))["takes"] if rf.exists() else {}
    slides, out = [], []
    for i, t in enumerate(texts, 1):
        sents = split_sents(spoken(t))
        # 默认参考音用句子本身作键；其他参考音用「参考音文件名|句子」，互不影响（没记过的沿用默认那次）
        takes = [retake.get(x, 0) if ref == REF_SELF else retake.get(f"{Path(ref).name}|{x}", retake.get(x, 0))
                 for x in sents]
        # 整张连读模式下这张第几次录。11-30：非默认参考音（慢参考音版）用自己的键，免得它的重录改动默认版
        st = retake.get(f"整张|{sents[0]}", 0) if ref == REF_SELF else \
            retake.get(f"{Path(ref).name}|整张|{sents[0]}", retake.get(f"整张|{sents[0]}", 0))
        h = hashlib.md5(f"{ref}|{sents}|{takes}|{mode}|{st}|{PROC}".encode()).hexdigest()[:10]
        f = aud / f"{i:02d}_{h}.wav"
        slides.append({"out": str(f), "sents": sents, "takes": takes, "slide_take": st})
        out.append(f)
    job = WORK / "本人配音任务.json"
    bf = WORK / "句边界_本人.json"
    job.write_text(json.dumps({"ref": ref, "mode": mode, "slides": slides, "bounds_out": str(bf)}, ensure_ascii=False),
                   encoding="utf-8")
    r = subprocess.run([f"{INDEX_DIR}/.venv/bin/python", str(HERE / "配音_本人声音.py"), str(job)], cwd=INDEX_DIR,
                       env={**__import__("os").environ, "HF_HOME": "~/voice_tools/.hfcache"})
    if r.returncode:
        sys.exit("本人声音配音失败")
    if mode == "sentence":                         # 整张连读模式的句边界由 对齐.py（Whisper）实测
        BOUND.update(json.loads(bf.read_text(encoding="utf-8")))
    return out


def lengthen_sentence_pauses(wavs, texts):
    """11-30 三版对比后：整张连读版语调最自然，但停顿分级不清（句末 0.30 s ≈ 逗号 0.25 s，短语中间偶有 0.6 s）。
    用 MMS 强制对齐拿到每个词的起止，再按讲稿标点给每个词间停顿重新分级（只动静音，不动有声部分）：
      句末（. ? !）：只加长不缩短，到 gap_before()+0.08（约 0.38–0.73 s，带小抖动）；
      逗号/冒号/分号：限制在 0.15–0.35 s（短了不补，免得切开词；长了压到 0.35）；
      无标点（短语中间）：超过 0.12 s 压到 0.12 s。
    新文件名加 _p；返回新的 wav 列表。"""
    import numpy as np
    import soundfile as sf
    sys.path.insert(0, str(HERE))
    from 配音_本人声音 import gap_before, tone, SR as SR_TTS
    from 关键词对齐 import words_of
    job = WORK / "句停顿对齐任务.json"
    real = [[x for x in re.split(r"(?<=[.?!])\s+", spoken(t)) if x.strip()] for t in texts]
    job.write_text(json.dumps([{"wav": str(w), "sents": r} for w, r in zip(wavs, real)], ensure_ascii=False),
                   encoding="utf-8")
    run([sys.executable, str(HERE / "关键词对齐.py"), str(job)], cwd=HERE)
    fa = json.loads((WORK / "强制对齐.json").read_text(encoding="utf-8"))
    out = []
    for w, r in zip(wavs, real):
        o = Path(w).with_name(Path(w).stem + "_p3.wav")
        out.append(o)
        if o.exists():
            continue
        x, sr = sf.read(str(w), dtype="float32")
        assert sr == SR_TTS, sr
        words = fa[Path(w).name]
        # 每个对齐词后面跟的标点：讲稿词 → words_of 拆成几个对齐词，标点记在最后一个上
        punct, sent_of = [], []
        for si, snt in enumerate(r):
            for tok in snt.split():
                n = len(words_of(tok))
                if n:
                    p = re.findall(r"[.,:;?!]+$", tok)
                    punct += [""] * (n - 1) + [p[0] if p else ""]
                    sent_of += [si] * n
        if len(punct) != len(words):              # 对不上就不动这张
            print("  停顿分级跳过", Path(w).name, len(punct), len(words)); out[-1] = Path(w); continue
        fr = int(0.01 * sr)
        rms = lambda i: 20 * np.log10(np.sqrt((x[i:i + fr] ** 2).mean()) + 1e-9)
        ops = []                                   # (静音起, 静音止, 新长度) 样点
        for k in range(len(words) - 1):
            i0, i1 = int((words[k][2] - 0.05) * sr), int((words[k + 1][1] + 0.05) * sr)
            # 词间最长一串静音帧（< −45 dB）
            best, run_, end = 0, 0, None
            for q in range(i0, max(i0, i1 - fr), fr):
                run_ = run_ + 1 if rms(q) < -45 else 0
                if run_ > best:
                    best, end = run_, q + fr
            a0, have = (end - best * fr if end else None), best * 0.01
            pc = punct[k]
            if pc and pc[-1] in ".?!":
                tgt = gap_before(r[sent_of[k]], r[sent_of[k + 1]]) + 0.08
                if tgt > have + 0.03:
                    if end is None:
                        mid = i0 + (i1 - i0) // 2
                        if rms(mid) > -35:          # 两句粘连且中间有声：不硬插
                            continue
                        ops.append((mid, mid, int(tgt * sr)))
                    else:
                        ops.append((a0, end, int(tgt * sr)))
            elif end is not None:
                cap = 0.35 if pc else 0.12
                if have > cap + 0.02:
                    ops.append((a0, end, int(cap * sr)))
        fd = int(0.005 * sr)                       # 第 32 轮：拼接处 5 ms 淡出/淡入，避免切口处起音过陡（"These" 7 ms 内跳 60 dB）
        ramp = np.linspace(0, 1, fd, dtype=np.float32)

        def faded(seg, fin, fout):
            seg = seg.copy()
            if fin and len(seg) > 2 * fd:
                seg[:fd] *= ramp
            if fout and len(seg) > 2 * fd:
                seg[-fd:] *= ramp[::-1]
            return seg
        parts, cur, first = [], 0, True
        for a0, a1, n in sorted(ops):
            if a0 < cur:
                continue
            old = a1 - a0
            if n >= old:                           # 加长：静音正中补底噪
                mid = a0 + old // 2
                parts += [faded(x[cur:mid], not first, True), tone((n - old + 1) / sr)[: n - old]]; cur = mid
            else:                                  # 压短：开头留 65%（词尾轻辅音在这里）
                head = int(n * 0.65)
                parts.append(faded(x[cur: a0 + head], not first, True)); cur = a1 - (n - head)
            first = False
        parts.append(faded(x[cur:], not first, False))
        sf.write(str(o), np.concatenate(parts), sr)
    return out


def duration(wav):
    import soundfile as sf
    info = sf.info(str(wav))
    return info.frames / info.samplerate


def make_segments(pngs, wavs, texts, keys, frames):
    """每张：静态图 + 语音（前留 LEAD、后留 TAIL 秒静音）→ 一段 mp4。"""
    seg = WORK / "段"
    seg.mkdir(parents=True, exist_ok=True)
    for f in list(seg.glob("*.mp4")) + list(seg.glob("*.mkv")):
        f.unlink()
    files, durs = [], []
    # "看这里"细蓝框（视频高亮.json，英寸坐标 → 1920×1080 像素：每英寸 144 像素）
    hl = json.loads((HERE / "视频高亮.json").read_text(encoding="utf-8"))
    boxes, masks = hl["boxes"], hl.get("masks", {})
    for i, (p, w) in enumerate(zip(pngs, wavs), 1):
        # 11-29 审片：时长取整到整帧（30 fps），否则每段视频比声音短一点，累积起来字幕/框会漂
        tail = TAILS[i - 1] if len(TAILS) >= i else TAIL
        d = math.ceil((LEAD + duration(w) + tail) * 30) / 30
        o = seg / f"{i:02d}.mkv"      # 11-29：分段用 mkv + 无损 PCM 声音；分段 AAC 每段多出 20–30 ms 填充，拼接后声音累计晚 1.1 秒
        b = boxes.get(keys[i - 1])
        vf = "null"

        def dbox(bx, en=None):
            x, y, bw, bh = (round(v * 144) for v in bx)
            e = f":enable='between(t,{en[0]:.2f},{en[1]:.2f})'" if en else ""
            return f"drawbox=x={x}:y={y}:w={bw}:h={bh}:color=0x0047BB@0.9:t=5{e}"
        # 结论遮罩（视频高亮.json 的 masks）：讲到那句之前，先用底色盖住结论（如「Blocked」）
        mk = masks.get(keys[i - 1], []) + masks.get("*", [])     # "*"：每张都盖（句号 999 = 整张都盖）
        if mk:
            spans = sentence_spans(texts[i - 1], duration(w), w)
            ms = []
            for k, bx, col in mk:
                t_lift = LEAD + when(texts[i - 1], w, k, duration(w))
                x, y, bw, bh = (round(v * 144) for v in bx)
                ms.append(f"drawbox=x={x}:y={y}:w={bw}:h={bh}:color=0x{col}:t=fill"
                          f":enable='lt(t,{t_lift if not (isinstance(k, int) and k >= len(spans)) else d + 1:.2f})'")
            mask_vf = ",".join(ms)
        else:
            mask_vf = ""
        if isinstance(b, list):                       # 一个固定的框
            vf = dbox(b)
        elif isinstance(b, dict):                     # 按句切换的框：时间与字幕切句一致
            spans = sentence_spans(texts[i - 1], duration(w), w)
            steps = b["steps"]
            parts = []
            for j, (k, bxs) in enumerate(steps):
                t_on = LEAD + when(texts[i - 1], w, k, duration(w)) if not (isinstance(k, int) and k >= len(spans)) else LEAD
                t_off = LEAD + when(texts[i - 1], w, steps[j + 1][0], duration(w)) if j + 1 < len(steps) else d
                parts += [dbox(bx, (t_on, t_off)) for bx in bxs]
            vf = ",".join(parts) or "null"           # 某步给空列表 = 这几句不画框
        if mask_vf:
            vf = mask_vf + ("" if vf == "null" else "," + vf)
        if keys[i - 1] in frames:                    # 插入的演示片段：几帧画面按句切换
            fr = frames[keys[i - 1]]
            spans = sentence_spans(texts[i - 1], duration(w), w)
            ins, parts, last = [], [], "[0:v]"
            for j, (k, img) in enumerate(fr):
                ins += ["-loop", "1", "-framerate", "30", "-i", str(HERE / img)]
                t_on = 0 if j == 0 else LEAD + when(texts[i - 1], w, k, duration(w))
                parts.append(f"{last}[{j}:v]overlay=enable='gte(t,{t_on:.2f})'[o{j}]")
                last = f"[o{j}]"
            run(["ffmpeg", "-y", *ins, "-i", str(w), "-filter_complex",
                 ";".join(parts) + f";{last}null[v];[{len(fr)}:a]afade=t=out:st={duration(w) - 0.03:.3f}:d=0.03,adelay={int(LEAD*1000)}:all=1,apad=whole_dur={d:.3f}[sp];anoisesrc=d={d:.3f}:c=pink:a=0.0004:r=22050[nz];[sp][nz]amix=inputs=2:duration=first:weights=1 1[a]",
                 "-map", "[v]", "-map", "[a]", "-t", f"{d:.3f}",
                 "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p", "-r", "30",
                 "-c:a", "pcm_s16le", "-ar", "48000", str(o)])
            files.append(o); durs.append(d)
            continue
        # 11-30 第 26 轮审片：每段首尾补的停顿（adelay/apad）是纯数字零，翻页处一进一出像断电——混入约 −72 dB 粉红底噪（amix 两路：语音权重 1）
        # 11-29：翻页用 0.3 秒淡入（上一张垫底，本张连同蓝框淡入），在开头留白里完成，不影响语音
        # 淡入的垫底用上一段最后一个画面（演示片段是它的最后一帧，不是第一帧）
        if i > 1 and keys[i - 2] in frames:
            prev = HERE / frames[keys[i - 2]][-1][1]
        else:
            prev = pngs[i - 2] if i > 1 else p
        run(["ffmpeg", "-y", "-loop", "1", "-framerate", "30", "-i", str(p), "-i", str(w),
             "-loop", "1", "-framerate", "30", "-i", str(prev),
             "-filter_complex", f"[0:v]{vf},format=rgba,fade=in:st=0:d={XFADE}:alpha=1[c];[2:v]drawbox=x=1836:y=32:w=65:h=46:color=0xFFFFFF:t=fill,drawbox=x=1820:y=990:w=60:h=50:color=0xFFFFFF:t=fill[pv];[pv][c]overlay=shortest=1,"
             f"format=yuv420p[v];[1:a]afade=t=out:st={duration(w) - 0.03:.3f}:d=0.03,adelay={int(LEAD*1000)}:all=1,apad=whole_dur={d:.3f}[sp];anoisesrc=d={d:.3f}:c=pink:a=0.0004:r=22050[nz];[sp][nz]amix=inputs=2:duration=first:weights=1 1[a]",
             "-map", "[v]", "-map", "[a]", "-t", f"{d:.3f}",
             "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p", "-r", "30",
             "-c:a", "pcm_s16le", "-ar", "48000", str(o)])
        files.append(o); durs.append(d)
    return files, durs


def srt_time(t):
    h, t = divmod(t, 3600); m, s = divmod(t, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"


def split_sents(text):
    """字幕与高亮共用的切句：只在句号、问号、叹号处断；太短的句子并到下一句。"""
    raw = [x.strip() for x in re.split(r"(?<=[.?!])\s+", text) if x.strip()]
    out = []
    for x in raw:
        if out and len(out[-1]) < 30:
            out[-1] += " " + x
        else:
            out.append(x)
    return out


BOUND = {}
WORDT = {}
FA = {}      # 音频文件名 → [[词, 开始, 结束, 第几句], ...]（关键词对齐.py，MMS_FA 强制对齐）   # 音频文件名 → [[词, 开始, 结束], ...]（对齐.py 生成），遮罩/演示帧可按关键词揭示


_AUD = {}


def voice_onset(wav, st, thr_db=-40):
    """Whisper 的词开始常把前面的停顿算进去（11-29 审片：第 33 张 "still" 早了 0.6 秒）：
    从 st 往后 1 秒内找第一个响度高于 thr_db 的 10 ms 帧，作为真正开口。"""
    import numpy as np
    import soundfile as sf
    if wav not in _AUD:
        _AUD[wav] = sf.read(str(wav), dtype="float32")
    w, sr = _AUD[wav]
    fr = int(0.01 * sr)
    db = lambda i: 20 * np.log10(np.sqrt((w[i:i + fr] ** 2).mean()) + 1e-9)
    end = min(len(w), int((st + 1.0) * sr)) - fr
    for i in range(int(st * sr), end, fr):
        if db(i) > thr_db:
            # 第 20 轮审片：有时先碰到的是上一个词的尾音（如 "is ‖ blocked"）——若这段声音不到 0.15 s、
            # 后面跟着 ≥40 ms 的闭塞静音，就跳过它，取闭塞之后的开口
            j, loud = i, 0
            while j < end and db(j) > thr_db and loud < 0.15 * sr:
                j += fr; loud += fr
            if loud < 0.15 * sr:
                k, quiet = j, 0
                while k < end and db(k) <= thr_db:
                    k += fr; quiet += fr
                if quiet >= 0.04 * sr and k < end:
                    return k / sr
            return i / sr
    return st


def snap(wav, st):
    """强制对齐的开始若落在停顿里（第 22 轮审片：第 33 张 "two hundred" 被放进 "No defense:" 后的停顿），
    往后找第一个有声帧；本来就在声音里则不动。"""
    import numpy as np
    import soundfile as sf
    if wav not in _AUD:
        _AUD[wav] = sf.read(str(wav), dtype="float32")
    w, sr = _AUD[wav]
    fr = int(0.01 * sr)
    db = lambda i: 20 * np.log10(np.sqrt((w[i:i + fr] ** 2).mean()) + 1e-9)
    i = int(st * sr)
    if i + fr >= len(w):
        return st
    # 11-30 第 27 轮审片：对齐的开始落在上一个词的轻尾音上（−30 ~ −40 dB，高于 −45 不算静音），
    # 后面 0.25 s 内又有 ≥80 ms 的静音（第 33 张 "No defense ‖ 208" 揭早 0.33 s）：跳到这段静音后的开口
    if -45 < db(i) < -28:
        run = 0
        for j in range(i, min(len(w) - fr, i + int(0.25 * sr)), fr):
            run = run + 1 if db(j) < -45 else 0
            if run >= 8:
                for k in range(j, min(len(w) - fr, j + int(0.6 * sr)), fr):
                    if db(k) > -40:
                        return k / sr
                break
    if db(i) > -45:
        return st
    for j in range(i, min(len(w) - fr, i + int(0.6 * sr)), fr):
        if db(j) > -40:
            return j / sr
    return st


def when(text, wav, k, speech):
    """该张第 k 句开始的秒数（不含 LEAD）；k 写成 [句号, "关键词"] 时，取该句里关键词开口前 0.1 秒。"""
    spans = sentence_spans(text, speech, wav)
    if isinstance(k, list):
        idx, kw = k
        a, b = spans[idx] if idx < len(spans) else (speech, speech)
        fa = FA.get(Path(wav).name)
        if fa:                                        # 优先用强制对齐（第 21 轮审片：比 Whisper 词开始准）
            from 关键词对齐 import words_of
            first = (words_of(kw) or [kw.lower()])[0]
            for x, st, en, si in fa:
                if si == idx and x == first:
                    return max(a, snap(wav, st) - 0.15)
        NUM = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5"}

        def norm(x):                                  # 只比字母数字，大小写不计；数字词与数字等同（Whisper 有时写 "0"）
            x = re.sub(r"[^a-z0-9]", "", x.lower())
            return NUM.get(x, x)
        key = norm(kw)
        for w, st, en in WORDT.get(Path(wav).name, []):
            if a - 0.3 <= st <= b + 0.3 and norm(w).startswith(key):
                return max(a, voice_onset(wav, st) - 0.1)
        print(f"  ⚠ 关键词 {kw!r} 在 {Path(wav).name} 第 {idx} 句没找到，退回句首")
        return a
    return spans[k][0] if k < len(spans) else speech + 1   # 音频文件名 → Whisper 测出的各句开始秒（对齐.py 生成）


def sentence_spans(text, speech, wav=None):
    """每句在该张语音里的 (开始, 结束) 秒：有 Whisper 对齐结果就用实测时间，否则按字数比例估算。"""
    sents = split_sents(text)
    b = BOUND.get(Path(wav).name) if wav else None
    if b is not None and len(b) == len(sents) - 1:
        cuts = [0.0] + b + [speech]
        return [(cuts[k], cuts[k + 1]) for k in range(len(sents))]
    total = sum(len(x) for x in sents)
    spans, t = [], 0.0
    for x in sents:
        dt = speech * len(x) / total
        spans.append((t, t + dt)); t += dt
    return spans


def make_srt(texts, wavs, durs, path, zh=None):
    """字幕：每张内按句子切，时长按字数比例分配到该张的语音段上。zh 给出时每句下面加一行中文（双语）。"""
    lines, t0, k = [], 0.0, 1
    for text, w, d in zip(texts, wavs, durs):
        # 切句与时间和高亮框共用 split_sents / sentence_spans（v3 在冒号处断出半句，已改为只在句末断）
        for x, (a, b) in zip(split_sents(text), sentence_spans(text, duration(w), w)):
            body = written(x) + (f"\n{zh[k - 1]}" if zh else "")
            lines += [str(k), f"{srt_time(t0 + LEAD + a)} --> {srt_time(t0 + LEAD + b)}", body, ""]
            k += 1
        t0 += d
    path.write_text("\n".join(lines), encoding="utf-8")
    return k - 1                                     # 字幕句数


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--speed", type=float, default=0.92)   # v2 起稍慢，方便非母语听众
    ap.add_argument("--tag", default="v1")
    ap.add_argument("--engine", default="self", choices=["self", "kokoro"])   # 11-29 起默认用本人声音
    ap.add_argument("--ref", default=REF_SELF)
    ap.add_argument("--prosody", default="sentence", choices=["sentence", "slide"])   # slide = 整张连读再放慢
    ap.add_argument("--zh", action="store_true")      # 11-29 用户要纯英文：默认不出双语版
    a = ap.parse_args()
    WORK.mkdir(exist_ok=True)
    # 合成 PPT 用装了 python-pptx 的基础环境（Kokoro 环境里不一定有）
    run(["~/miniconda3/bin/python", str(HERE / "合成完整版.py")], cwd=HERE)
    texts = [x["text"] for x in json.loads((HERE / "讲稿.json").read_text(encoding="utf-8"))["slides"]]
    pngs = render_slides()
    if len(pngs) != len(texts):
        sys.exit(f"幻灯片 {len(pngs)} 张，讲稿 {len(texts)} 段，对不上")
    # 插入只在视频里出现的片段（演示）：keys 记每段对应原第几张（或插段名），蓝框和章节按它查
    keys = [str(i) for i in range(1, len(texts) + 1)]
    ins = json.loads((HERE / "视频插段.json").read_text(encoding="utf-8"))["inserts"]
    frames = {}
    for x in sorted(ins, key=lambda x: -x["after"]):
        if x["key"] == "demo":                       # 演示画面每次重新真跑一遍演示再画
            run(["~/miniconda3/bin/python", str(HERE / "演示片段.py"), str(pngs[x["after"] - 1]),
                 str(WORK / "演示")], cwd=HERE)
        k = keys.index(str(x["after"])) + 1
        keys.insert(k, x["key"]); texts.insert(k, x["text"]); pngs.insert(k, HERE / x["frames"][0][1])
        frames[x["key"]] = x["frames"]
    wavs = tts_self(texts, a.ref, a.prosody) if a.engine == "self" else tts_all(texts, a.voice, a.speed)
    if a.engine == "self" and a.prosody == "slide":
        wavs = lengthen_sentence_pauses(wavs, texts)
    # 用 Whisper 测每句的真实开始时间（字幕、蓝框按它切换）；faster_whisper 在基础环境里
    jobs = WORK / "对齐任务.json"
    jobs.write_text(json.dumps([{"wav": str(w), "sents": split_sents(t), "text": t} for w, t in zip(wavs, texts)]),
                    encoding="utf-8")
    run(["~/miniconda3/bin/python", str(HERE / "对齐.py"), str(jobs)], cwd=HERE)   # 逐词时间（关键词揭示用）
    WORDT.update(json.loads((WORK / "词时间.json").read_text(encoding="utf-8")))
    run([sys.executable, str(HERE / "关键词对齐.py"), str(jobs)], cwd=HERE)
    FA.update(json.loads((WORK / "强制对齐.json").read_text(encoding="utf-8")))
    if a.engine == "kokoro":                       # 逐句合成时句边界已知；Kokoro 用 Whisper 实测
        run(["~/miniconda3/bin/python", str(HERE / "对齐.py"), str(jobs)], cwd=HERE)
        BOUND.update(json.loads((WORK / "句边界3.json").read_text(encoding="utf-8")))
    elif a.prosody == "slide":
        # 11-30 第 32 轮审片：整张连读用 Whisper 词界定句边界，有 4 处字幕早 0.7–1.0 s（边界落在上一句末词里）。
        # 改用 MMS 强制对齐：每个字幕单元第一个词的开始 → snap 到开口 → 提前 0.08 s
        for w in wavs:
            fw = FA.get(Path(w).name, [])
            n = max([q[3] for q in fw], default=0) + 1
            st = []
            for si in range(1, n):
                ws_ = [q for q in fw if q[3] == si]
                t = snap(w, ws_[0][1]) - 0.08 if ws_ else (st[-1] if st else 0.0)
                st.append(round(max(t, st[-1] if st else 0.0), 3))
            BOUND[Path(w).name] = st
    pages = {str(x["no"]): x["page"].split(" · ")[0] for x in json.loads((HERE / "讲稿.json").read_text(encoding="utf-8"))["slides"]}
    grp = [pages.get(k, k) for k in keys]          # 插入的演示自成一组
    TAILS[:] = [TAIL_SAME if j + 1 < len(grp) and grp[j + 1] == grp[j] else TAIL_NEW for j in range(len(grp))]
    # 11-30 第 24 轮审片：翻页停顿 15 处全是 1.25 s、20 处全是 0.75 s，太整齐；按段号加固定小抖动（同页 ±0.06，换页 ±0.12）
    for j in range(len(TAILS)):
        h = int(hashlib.md5(f"tail{j}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
        TAILS[j] += (2 * h - 1) * (0.06 if TAILS[j] == TAIL_SAME else 0.12)
    for j, t in enumerate(texts):                  # 一句话跨两张（本张以逗号结尾）：翻页停顿要短，像逗号（第 23 轮审片：曾停 0.75 s）
        if t.rstrip().endswith(","):
            TAILS[j] = 0.0
    segs, durs = make_segments(pngs, wavs, texts, keys, frames)
    lst = WORK / "拼接清单.txt"
    lst.write_text("".join(f"file '{s}'\n" for s in segs), encoding="utf-8")
    srt = HERE.parent / f"CaMeL_讲解视频_{a.tag}.srt"
    make_srt(texts, wavs, durs, srt)
    out = HERE.parent / f"CaMeL_讲解视频_{a.tag}.mp4"
    # 拼接，并把字幕作为可开关的软字幕封进去
    # 章节标记（播放器里可直接跳到某一段）：从第几张开始 → 章节名
    CHAPTERS = [(1, "Intro"), (2, "Part 1: CaMeL"), (3, "The problem"), (6, "CaMeL's design"), (12, "AgentDojo setup"),
                (15, "Results"), (17, "Across models"), (20, "Two gaps"), (22, "Part 2: EffectShield"),
                (26, "When attacks work"), (29, "Same tag"), (31, "What to check"), (32, "Sequence check"), ("demo", "Demo"), (33, "324 runs"), (34, "Take-aways")]
    starts = [sum(durs[:i]) for i in range(len(durs) + 1)]
    meta = WORK / "章节.txt"
    lines = [";FFMETADATA1"]
    for j, (k, name) in enumerate(CHAPTERS):
        end = starts[keys.index(str(CHAPTERS[j + 1][0]))] if j + 1 < len(CHAPTERS) else starts[-1]
        lines += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(starts[keys.index(str(k))] * 1000)}",
                  f"END={int(end * 1000)}", f"title={name}"]
    meta.write_text("\n".join(lines) + "\n", encoding="utf-8")
    # 拼接 → 整片响度统一到 -16 LUFS（各张单独配音，音量会有起伏）→ 封入软字幕和章节
    tmp = WORK / "拼接.mkv"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(tmp)])
    # 11-30 第 31 轮审片：单遍 loudnorm 对语音偏低（实测 −17.2 LUFS）→ 两遍：先测，再按测量值线性调整
    r1 = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(tmp), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
                         "-f", "null", "-"], capture_output=True, text=True)
    mj = json.loads(r1.stderr[r1.stderr.rindex("{"): r1.stderr.rindex("}") + 1])
    ln = ("loudnorm=I=-16:TP=-1.5:LRA=11:linear=true:"
          f"measured_I={mj['input_i']}:measured_TP={mj['input_tp']}:measured_LRA={mj['input_lra']}:"
          f"measured_thresh={mj['input_thresh']}:offset={mj['target_offset']}")
    run(["ffmpeg", "-y", "-i", str(tmp), "-i", str(srt), "-i", str(meta), "-map_chapters", "2",
         "-map", "0:v", "-map", "0:a", "-map", "1",
         "-c:v", "copy", "-af", ln, "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
         "-c:s", "mov_text", "-metadata:s:s:0", "language=eng", str(out)])
    # 另出一版把字幕烧进画面（网页、微信等播放器不显示内嵌软字幕）：底部半透明深色条、白字
    burned = HERE.parent / f"CaMeL_讲解视频_{a.tag}_字幕版.mp4"
    # v4：幻灯片缩到 90% 放在上方，字幕放在底部白色带里，不会挡住页面内容（v3 挡住了第 33 张的关键数字 0）
    style = ("FontName=Nimbus Sans,FontSize=14,PrimaryColour=&H001A1A1A,BorderStyle=1,"
             "Outline=0,Shadow=0,MarginV=6,MarginL=45,MarginR=45,WrapStyle=0")   # 11-30 第 31 轮：左右留边，长句均分成两行（原来近 1750 px 一整行贴边）
    vf = f"scale=1728:972,pad=1920:1080:96:0:white,subtitles={srt}:force_style='{style}'"
    run(["ffmpeg", "-y", "-i", str(out), "-vf", vf,
         "-map", "0:v", "-map", "0:a", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-tune", "stillimage",
         "-pix_fmt", "yuv420p", "-c:a", "copy", str(burned)])
    # 双语字幕版（用户练讲时要对照中文意思）：幻灯片缩到 85%，底部留两行字幕的位置
    zh = json.loads((HERE / "字幕_中文.json").read_text(encoding="utf-8"))["lines"]
    n_en = make_srt(texts, wavs, durs, WORK / "句数.srt")
    if not a.zh:
        pass
    elif len(zh) == n_en:
        srt2 = HERE.parent / f"CaMeL_讲解视频_{a.tag}_双语.srt"
        make_srt(texts, wavs, durs, srt2, zh)
        style2 = ("FontName=Noto Sans CJK SC,FontSize=13,PrimaryColour=&H001A1A1A,BorderStyle=1,"
                  "Outline=0,Shadow=0,MarginV=4")
        vf2 = f"scale=1632:918,pad=1920:1080:144:0:white,subtitles={srt2}:force_style='{style2}'"
        bi = HERE.parent / f"CaMeL_讲解视频_{a.tag}_双语字幕版.mp4"
        run(["ffmpeg", "-y", "-i", str(out), "-vf", vf2, "-map", "0:v", "-map", "0:a", "-c:v", "libx264",
             "-preset", "medium", "-crf", "20", "-tune", "stillimage", "-pix_fmt", "yuv420p", "-c:a", "copy", str(bi)])
        print(f"  双语字幕版：{bi.name}")
    else:
        print(f"  中文字幕 {len(zh)} 句，英文 {n_en} 句，对不上，跳过双语版")
    print(f"已生成：{out.name} 与 {burned.name}，时长 {sum(durs)/60:.1f} 分钟，{len(segs)} 张")


if __name__ == "__main__":
    main()
