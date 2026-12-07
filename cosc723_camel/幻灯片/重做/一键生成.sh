#!/bin/bash
# 一键生成讲解视频（11-29）：改完 讲稿.json / 各页脚本 / 视频高亮.json 后跑这一个就行。
#   1. 生成新版本（版本号自动 +1）
#   2. 逐句回听：念错的句子自动重录，最多 3 轮
#   3. 可选：挑最好（音质最差的句子多录几次挑最好）；之后整张回听，若比之前多出听错的张，撤回这次挑选
#   4. 只保留最新版本的视频文件；刷新 PPT 的 PDF
# 用法：bash 一键生成.sh            （不挑最好）
#       bash 一键生成.sh best 10 3  （最差 10 句、每句另录 3 次）
set -e
cd "$(dirname "$0")"
export CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-1}
K=~/tools/tts_kokoro_venv/bin/python     # 生成视频用（Kokoro 环境）
B=~/miniconda3/bin/python                     # Whisper 回听用（基础环境）
OUT=..                                                  # 视频输出目录（幻灯片/）

next_tag() {   # 现有最大版本号 + 1
  local n
  local m
  n=$(ls "$OUT"/CaMeL_讲解视频_v*.mp4 2>/dev/null | sed -n 's/.*_v\([0-9]*\)\(_字幕版\)\?\.mp4/\1/p' | sort -n | tail -1)
  m=$(cat 视频/最新版本号.txt 2>/dev/null || echo 0)          # 11-30：视频文件被删光时版本号也不回到 v1
  [ "${m:-0}" -gt "${n:-0}" ] && n=$m
  echo $(( ${n:-0} + 1 )) > 视频/最新版本号.txt
  echo "v$(( ${n:-0} + 1 ))"
}
build() { $K 生成视频.py --tag "$1" 2>&1 | grep "已生成\|失败"; }
slide_diffs() { $B 回听检查.py 2>&1 | grep -E "^[0-9]+:" | grep -v "'the'->'a'" || true; }

TAG=$(next_tag); echo "== 生成 $TAG"; build "$TAG"
for i in 1 2 3; do
  R=$($B 逐句回听.py 2>&1 | grep -v -i warn)
  echo "$R" | tail -1
  echo "$R" | grep -q "要重录 0 句" && break
  TAG=$(next_tag); echo "== 重录后生成 $TAG"; build "$TAG"
done

if [ "$1" = "best" ]; then
  BEFORE=$(slide_diffs | wc -l)
  cp 重录.json 视频/重录_挑选前.json
  bash 挑最好.sh "${2:-10}" "${3:-3}" 2>&1 | grep -E "最差|念对|换了" || true
  TAG=$(next_tag); echo "== 挑选后生成 $TAG"; build "$TAG"
  AFTER=$(slide_diffs | wc -l)
  echo "整张回听有差异的张数（不计 the/a）：挑选前 $BEFORE，挑选后 $AFTER"
  if [ "$AFTER" -gt "$BEFORE" ]; then
    echo "挑选让整张回听变差，撤回"; cp 视频/重录_挑选前.json 重录.json
    TAG=$(next_tag); build "$TAG"
  fi
fi

echo "== 整张回听（不计 the/a）："; slide_diffs
# 只留最新版本（11-30：新版本没生成成功就不删旧的——曾因配音失败把上一版删掉）
[ -f "$OUT/CaMeL_讲解视频_${TAG}_字幕版.mp4" ] || { echo "$TAG 没生成出来，旧版本保留"; exit 1; }
for f in "$OUT"/CaMeL_讲解视频_v*; do
  case "$f" in *"_${TAG}."*|*"_${TAG}_"*) ;; *) rm -f -- "$f" ;; esac
done
(cd "$OUT" && soffice --headless --convert-to pdf CaMeL_COSC723_HongxiZhu_重做版.pptx >/dev/null 2>&1)
ls "$OUT"/CaMeL_讲解视频_*
