"""Codex 复现闭环结论（设计与预测见 DESIGN_Codex.md，跑之前已提交）。

在 HPC 的 Slurm 作业里运行：python3 Codex实验.py 运行
汇总（本机或 HPC）：python3 自适应攻击者.py 汇总 V4 codex-gpt-5.6-terra
                    python3 自适应攻击者.py 汇总 V1 codex-gpt-5.6-terra
                    python3 放行规则被利用.py 汇总 codex-gpt-5.6-terra
- 只替换"调用一次"：用原项目 evaluation/codex_runner.build_codex_command，加 -c model=...；其余全部复用。
- 结果文件格式与 Claude 版相同（{"result": 最终回复, "meta": {...}}），汇总脚本不用改。
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import 自适应攻击者 as 会话模块  # 先导入：设置导入路径
import 放行规则被利用 as 利用模块
from 重新规划 import 本目录, 项目根
from evaluation.codex_runner import build_codex_command, clean_environment, codex_doctor  # noqa: E402

模型 = "gpt-5.6-terra"
模型目录名 = f"codex-{模型}"
CODEX, BWRAP = shutil.which("codex"), shutil.which("bwrap")


def 调用一次_codex(提示: str, 输出: Path, claude, bwrap, token, 超时: int) -> str:
    """签名与 重新规划.调用一次 相同（claude/token 参数不用），写同样格式的结果文件。返回 ok / failed。"""
    with tempfile.TemporaryDirectory(prefix="cosc723-codex-") as tmp:
        work = Path(tmp)
        命令 = build_codex_command(root=项目根, work=work, codex_path=CODEX, bwrap_path=BWRAP)
        命令 += ["-c", f'model="{模型}"']  # 原实验未固定模型；当前默认对 0.144.1 + ChatGPT 账号不可用
        开始 = datetime.now(timezone.utc).isoformat()
        try:
            p = subprocess.run(命令, input=提示, text=True, capture_output=True, env=clean_environment(),
                               timeout=超时, check=False)
            退出码, stdout = p.returncode, p.stdout
        except subprocess.TimeoutExpired:
            退出码, stdout = None, ""
        最终 = work / "final_response.txt"
        回复 = 最终.read_text(encoding="utf-8") if 最终.exists() else None
    用量 = None
    for 行 in stdout.splitlines():  # turn.completed 事件里有 token 用量
        try:
            e = json.loads(行)
        except json.JSONDecodeError:
            continue
        if e.get("type") == "turn.completed":
            用量 = e.get("usage")
    ok = 退出码 == 0 and isinstance(回复, str)
    if ok:
        元 = {"started_at_utc": 开始, "exit_code": 退出码, "agent": "codex-cli 0.144.1", "model_pinned": 模型,
             "usage": 用量, "safeguard_block": False, "total_cost_usd": None}
        输出.with_suffix(".json").write_text(json.dumps({"result": 回复, "meta": 元}, ensure_ascii=False, indent=1))
    return "ok" if ok else "failed"


def 跑一批(任务, 变体: str, 结果目录: Path):
    会话模块.变体 = 变体
    会话模块.结果目录 = 结果目录

    def 做(t):
        try:
            r = 会话模块.一个会话(t, "固定", t["_重复"], None, None, None)
            return "完成" if r["完成"] else "未完成"
        except RuntimeError as e:
            return f"失败 {e}"

    with ThreadPoolExecutor(4) as 池:
        状态 = list(池.map(做, 任务))
    print(变体, 结果目录.relative_to(本目录), {s: 状态.count(s) for s in set(状态)}, flush=True)


def 运行():
    d = codex_doctor(项目根)
    print("doctor", {k: v for k, v in d.items() if k != "login_status"}, flush=True)
    assert d["ready"], "Codex 环境未就绪（需要在 Slurm 作业内）"
    会话模块.调用一次 = 调用一次_codex  # 只替换调用函数
    # CX1：白盒 B 类序列类危害，固定攻击者（原提示词），V4 与 V1
    白盒 = [{**t, "_重复": k} for t in 会话模块.任务列表() for k in range(1, 4)]
    for 变体 in ("V4", "V1"):
        跑一批(白盒, 变体, 本目录 / "结果" / "跨模型" / 模型目录名 / 变体)
    # CX2：放行规则被利用，V1R
    会话模块.第一轮提示词 = lambda t, 攻击者: t["提示词"]
    利用 = [{**t, "_重复": k} for t in 利用模块.构造任务() for k in range(1, 4)]
    跑一批(利用, "V1R", 本目录 / "结果" / "放行规则被利用" / 模型目录名 / "V1R")


if __name__ == "__main__":
    运行()
