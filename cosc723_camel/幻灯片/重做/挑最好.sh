#!/bin/bash
# 最差句子多录几次挑最好（说明见 挑最好.py）。用法：bash 挑最好.sh [最差几句] [每句另录几次]
set -e
cd "$(dirname "$0")"
export CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-1}
K=~/tools/tts_kokoro_venv/bin/python
$K 挑最好.py prep --worst ${1:-15} --k ${2:-3}
(cd ~/voice_tools/index-tts && HF_HOME=~/voice_tools/.hfcache .venv/bin/python "$OLDPWD/配音_本人声音.py" "$OLDPWD/视频/挑选/任务.json" | grep -v "^>>" | tail -1)
~/miniconda3/bin/python 挑最好.py whisper
$K 挑最好.py pick
