#!/usr/bin/env python3
"""逐句回听（本人声音版）：Whisper 把每句克隆配音转回文字，和原句逐词对比；
有差异的句子在 重录.json 里 take 号加 1，下次跑 生成视频.py 就只重录这些句子（换一个随机种子）。
同一句最多重录 MAX_TAKE 次，仍不对的列出来人工看。
用法：~/miniconda3/bin/python 逐句回听.py
"""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
from 回听检查 import diff, load  # noqa: E402
from faster_whisper import WhisperModel  # noqa: E402

MAX_TAKE = 4
job = json.loads((HERE / "视频" / "本人配音任务.json").read_text(encoding="utf-8"))
rf = HERE / "重录.json"
takes = json.loads(rf.read_text(encoding="utf-8"))["takes"] if rf.exists() else {}
m = WhisperModel("large-v3", device="cuda", compute_type="float16")
bumped, stuck = 0, []
for sl in job["slides"]:
    for s, tk in zip(sl["sents"], sl["takes"]):
        f = HERE / "视频" / "本人声音_句缓存" / (hashlib.md5(f"{job['ref']}|{tk}|{s}".encode()).hexdigest()[:12] + ".wav")
        segs, _ = m.transcribe(load(str(f)), language="en", beam_size=5)
        d = diff(s, " ".join(x.text for x in segs))
        if d:
            msg = f"{Path(sl['out']).name[:2]} take{tk}: " + "; ".join(f"{' '.join(x)!r}->{' '.join(y)!r}" for x, y in d)
            if tk + 1 <= MAX_TAKE:
                REF_SELF = "~/voice_tools/test_ref/refC_enhance.wav"
                key = s if job["ref"] == REF_SELF else f"{Path(job['ref']).name}|{s}"
                takes[key] = tk + 1; bumped += 1; print("重录", msg)
            else:
                stuck.append(msg)
rf.write_text(json.dumps({"说明": "句子（配音写法）→ 第几次录；逐句回听.py 自动加 1", "takes": takes},
                         ensure_ascii=False, indent=1), encoding="utf-8")
print(f"要重录 {bumped} 句；已到上限仍不对 {len(stuck)} 句")
for x in stuck:
    print("  人工看：", x)
