#!/usr/bin/env python3
"""
关键词对齐（11-29 第 21 轮审片）：用 MMS_FA 强制对齐（已知讲稿 → 音频）给出每个词的开口时刻，供"说到关键词才揭示"用。
Whisper 的词开始常落在前一个词里（"becomes ‖ unsafe"、"check ‖ allows"），揭示早 0.25–0.5 s；
审片实测强制对齐的词开始比真实开口晚 0–0.08 s，取 开始 − 0.15 s 揭示最稳。

在 Kokoro 环境里跑（有 torchaudio、num2words）：
  ~/tools/tts_kokoro_venv/bin/python 关键词对齐.py 视频/对齐任务.json
输出：视频/强制对齐.json：{音频文件名: [[词, 开始秒, 结束秒, 第几句], ...]}（按音频文件名缓存）
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "视频" / "强制对齐.json"
sys.path.insert(0, str(HERE))


def words_of(token):
    """一个讲稿词 → MMS 能对齐的小写字母词（数字读成英文，66.7 → sixty six point seven）。"""
    from num2words import num2words
    out = []
    for part in re.findall(r"[A-Za-z']+|\d+(?:\.\d+)?", token):
        if part[0].isdigit():
            txt = num2words(float(part) if "." in part else int(part)).replace("-", " ").replace(",", " ")
            out += [x for x in txt.split() if x != "and"]
        else:
            x = re.sub(r"[^a-z]", "", part.lower())
            if x:
                out.append(x)
    return out


def main():
    import torch
    import torchaudio
    import soundfile as sf
    from torchaudio.pipelines import MMS_FA as bundle
    jobs = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    done = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    todo = [j for j in jobs if Path(j["wav"]).name not in done]
    if todo:
        dev = "cuda" if torch.cuda.is_available() else "cpu"
        model = bundle.get_model().to(dev).eval()
        tok, aligner = bundle.get_tokenizer(), bundle.get_aligner()
        from 生成视频 import spoken  # noqa: E402  配音用的写法（与音频一致）
        for j in todo:
            w, sr = sf.read(j["wav"], dtype="float32")
            wav = torchaudio.functional.resample(torch.from_numpy(w)[None], sr, bundle.sample_rate).to(dev)
            words, sent_of = [], []
            for si, s in enumerate(j["sents"]):
                for t in spoken(s).split():
                    for x in words_of(t):
                        words.append(x); sent_of.append(si)
            with torch.inference_mode():
                emission, _ = model(wav)
                spans = aligner(emission[0], tok(words))
            ratio = wav.shape[1] / emission.shape[1] / bundle.sample_rate
            done[Path(j["wav"]).name] = [[x, round(sp[0].start * ratio, 3), round(sp[-1].end * ratio, 3), si]
                                         for x, sp, si in zip(words, spans, sent_of)]
        OUT.write_text(json.dumps(done, ensure_ascii=False), encoding="utf-8")
    print(f"强制对齐：新算 {len(todo)} 段，共 {len(done)} 段")


if __name__ == "__main__":
    main()
