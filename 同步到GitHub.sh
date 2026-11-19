#!/usr/bin/env bash
# 把 effectshield/ 目录同步到独立的私有仓库 github.com/zhuhxi/effectshield（main 分支）。
#
# 用法（在任意目录运行）：
#   bash ~/CDEIT/eit_fenicsx/effectshield/同步到GitHub.sh "提交MSG"
#
# 做三件事：
#   1. 只提交 effectshield/ 目录下的改动（不碰大仓库里其他目录、也不碰别人暂存的文件）；
#   2. 用 git subtree split 把 effectshield/ 的历史拆到本地分支 effectshield-standalone；
#   3. 推送到远程 effectshield 的 main 分支（只做快进推送，不强推）。
set -euo pipefail

REPO_ROOT=~/CDEIT/eit_fenicsx
MSG="${1:-EffectShield 里程碑同步}"
cd "$REPO_ROOT"

# 第 1 步：只提交 effectshield/ 下的改动；没有改动就跳过
git add -- effectshield
if ! git diff --cached --quiet -- effectshield; then
  git commit -q -m "$MSG" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- effectshield
  echo "已提交：$(git log --oneline -1)"
else
  echo "effectshield/ 没有新改动，跳过提交"
fi

# 第 2 步：拆分历史（增量，几秒钟）
git branch -f effectshield-standalone "$(git subtree split --prefix=effectshield 2>/dev/null)"

# 第 3 步：推送（远程不存在时先添加）
git remote get-url effectshield >/dev/null 2>&1 \
  || git remote add effectshield git@github.com:zhuhxi/effectshield.git
git push effectshield effectshield-standalone:main
echo "已同步到 https://github.com/zhuhxi/effectshield"
