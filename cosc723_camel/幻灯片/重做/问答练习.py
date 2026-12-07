#!/usr/bin/env python3
"""
问答练习音频（11-29）：老师提问（本地 Kokoro 男声 am_michael）→ 停 2 秒（自己先想）→ 本人克隆声音念准备好的回答 → 停 2.5 秒。
稿子在 问答练习.json；回答逐句用 配音_本人声音.py 合成（同一套句缓存），再用 Whisper 逐词核对。
用法：CUDA_VISIBLE_DEVICES=1 ~/tools/tts_kokoro_venv/bin/python 问答练习.py
输出：上一级目录 CaMeL_问答练习.mp3 和 CaMeL_问答练习.md（文字版）
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import importlib.util
_spec = importlib.util.spec_from_file_location("gv", HERE / "生成视频.py")
GV = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(GV)

W = HERE / "视频" / "问答"
SR = 24000


def main():
    W.mkdir(parents=True, exist_ok=True)
    items = json.loads((HERE / "问答练习.json").read_text(encoding="utf-8"))["items"]
    # 1. 回答：本人声音（逐句、缓存、句间按句型停顿）
    rf = HERE / "重录.json"                      # 与视频共用：某句念错就把它的 take 加 1
    retake = json.loads(rf.read_text(encoding="utf-8"))["takes"] if rf.exists() else {}
    slides = []
    for i, it in enumerate(items):
        sents = GV.split_sents(GV.spoken(it["a"]))
        slides.append({"out": str(W / f"a{i:02d}.wav"), "sents": sents, "takes": [retake.get(x, 0) for x in sents]})
    job = W / "任务.json"
    job.write_text(json.dumps({"ref": GV.REF_SELF, "slides": slides, "bounds_out": str(W / "_b.json")},
                              ensure_ascii=False), encoding="utf-8")
    import os
    r = subprocess.run([f"{GV.INDEX_DIR}/.venv/bin/python", str(HERE / "配音_本人声音.py"), str(job)], cwd=GV.INDEX_DIR,
                       env={**os.environ, "HF_HOME": "~/voice_tools/.hfcache"}, capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[-800:])
    # 2. 提问：Kokoro 男声（不是本人，听起来像老师在问）
    from kokoro import KPipeline
    pipe = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
    parts = []
    def sil(t): return np.zeros(int(t * SR), np.float32)
    def load(p):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                             capture_output=True).stdout
        return np.frombuffer(raw, np.float32)
    md = ["# CaMeL 问答练习（8 题）", "", "听法：老师提问后停 2 秒，先自己用英文回答，再听准备好的答案。", ""]
    for i, it in enumerate(items):
        q = np.concatenate([np.asarray(a.cpu() if hasattr(a, "cpu") else a) for _, _, a in
                            pipe(f"Question {i + 1}. {it['q'].replace('CaMeL', 'Camel')}", voice="am_michael", speed=0.95)])
        parts += [q.astype(np.float32), sil(2.0), load(slides[i]["out"]), sil(2.5)]
        md += [f"## {i + 1}. {it['q']}", "", it["a"], ""]
    wav = W / "问答练习.wav"
    sf.write(wav, np.concatenate(parts), SR)
    out = HERE.parent / "CaMeL_问答练习.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                    "-ar", "44100", "-b:a", "128k", str(out)], check=True)
    (HERE.parent / "CaMeL_问答练习.md").write_text("\n".join(md), encoding="utf-8")
    print(f"已生成：{out.name}，{len(np.concatenate(parts)) / SR / 60:.1f} 分钟")


if __name__ == "__main__":
    main()
