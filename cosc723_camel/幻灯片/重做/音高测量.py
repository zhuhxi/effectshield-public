#!/usr/bin/env python3
"""
音高测量（11-30 第 26 轮审片）：给一组 wav 算句尾音高走向和尖声，供 挑语调.py 用。
需要 parselmouth（Praat），只在 rvc 环境里有：
  ~/miniconda3/envs/rvc/bin/python 音高测量.py a.wav b.wav ...
每个文件输出一行 JSON：
  rise：最后一个有声段末 250 ms 的音高中位数 比 它前面 500 ms 的中位数 高多少半音（问句要 >0，越大越像上扬）
  squeak：句尾 400 ms 内音高超过全句中位数 1.8 倍、连续 ≥50 ms 的时长（秒）；>0 就是尖声/破音
"""
import json
import sys

import numpy as np
import parselmouth


def measure(path):
    snd = parselmouth.Sound(path)
    p = snd.to_pitch(time_step=0.01, pitch_floor=60, pitch_ceiling=500)
    f = p.selected_array["frequency"]            # 0 = 无声
    t = p.xs()
    v = np.where(f > 0)[0]
    if len(v) < 10:
        return {"file": path, "rise": 0.0, "squeak": 0.0}
    med = float(np.median(f[v]))
    # 尖声：句尾 400 ms 内连续高于 1.8 倍中位数的帧（先在原始音高上找；查整句会把句中 s/sh 擦音误判成尖声）
    hi = (t > t[v[-1]] - 0.4) & (f > 1.8 * med)
    run = best = 0
    for h in hi:
        run = run + 1 if h else 0
        best = max(best, run)
    # 算句尾走向前先去掉离群帧（尖声、倍频/半频错判），否则一个尖声就会被当成"上扬"
    f = np.where((f > 1.6 * med) | (f < 0.6 * med), 0, f)
    v = np.where(f > 0)[0]
    end_t = t[v[-1]]
    tail = f[(t > end_t - 0.25) & (f > 0)]
    before = f[(t > end_t - 0.75) & (t <= end_t - 0.25) & (f > 0)]
    rise = 12 * np.log2(np.median(tail) / np.median(before)) if len(tail) and len(before) else 0.0
    return {"file": path, "rise": round(float(rise), 2), "squeak": round(best * 0.01, 2), "median": round(med, 1)}


if __name__ == "__main__":
    for a in sys.argv[1:]:
        print(json.dumps(measure(a)))
