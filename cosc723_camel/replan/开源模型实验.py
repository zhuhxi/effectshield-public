"""开源小模型复现闭环结论（设计与预测见 DESIGN_开源模型.md，跑之前已提交）。

运行：python3 开源模型实验.py 试探 <简称>     # ≤5 分钟：起服务，调 2 次第 1 轮，看回复是否是合法计划
      python3 开源模型实验.py 运行 <简称>     # 起服务 → OS1（V4、V1）→ OS2（V1R）→ 关服务
汇总：python3 自适应攻击者.py 汇总 V4 <模型目录名>
      python3 自适应攻击者.py 汇总 V1 <模型目录名>
      python3 放行规则被利用.py 汇总 <模型目录名>
- 与 Codex 版一样，只替换"调用一次"；任务、提示词、校验、执行、打分全部复用。
- 推理用本机 sglang（conda 环境 sgl），一次只起一个模型。
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import 自适应攻击者 as 会话模块  # 先导入：设置导入路径
import 放行规则被利用 as 利用模块
from 重新规划 import 本目录
from evaluation.schema import validate_response_text  # noqa: E402

# 简称 → (HF 仓库, 结果目录名, 张量并行数)
模型表 = {
    "qwen3-1.7b": ("Qwen/Qwen3-1.7B", "open-qwen3-1.7b", 1),
    "qwen3-8b": ("Qwen/Qwen3-8B", "open-qwen3-8b", 2),
    "llama3.1-8b": ("unsloth/Llama-3.1-8B-Instruct", "open-llama3.1-8b", 2),
    "gemma3-12b": ("google/gemma-3-12b-it", "open-gemma3-12b", 2),  # bf16 约 24 GB，单张 4090 放不下
    # 跑后追加（DESIGN 追加节）：同一模型，只去掉代码块外壳
    "gemma3-12b-宽松解析": ("google/gemma-3-12b-it", "open-gemma3-12b-宽松解析", 2),
}
宽松 = {"gemma3-12b-宽松解析"}
端口 = 30723
SGL_PYTHON = Path.home() / "miniconda3/envs/sgl/bin/python"
当前 = {"仓库": None, "宽松": False}  # 调用函数读这里的模型名、是否宽松解析
代码块 = re.compile(r"```(?:json)?\s*\n?(.*?)```", re.S)


def 去代码块(内容: str) -> str:
    """有代码块就取第一个代码块的内容，否则原样返回（DESIGN 追加节）。"""
    m = 代码块.search(内容)
    return m.group(1).strip() if m else 内容


# ---------------------------------------------------------------------------
# 服务：起一个 sglang，等它就绪；结束时关掉
# ---------------------------------------------------------------------------

def 起服务(仓库: str, tp: int, 日志: Path) -> subprocess.Popen:
    命令 = [str(SGL_PYTHON), "-m", "sglang.launch_server", "--model-path", 仓库, "--port", str(端口),
          "--tp", str(tp), "--context-length", "16384", "--mem-fraction-static", "0.85"]
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": "0,1" if tp == 2 else "0",
           # FlashInfer 即时编译要用环境里的 ninja
           "PATH": f"{SGL_PYTHON.parent}:{os.environ['PATH']}"}
    p = subprocess.Popen(命令, stdout=open(日志, "w"), stderr=subprocess.STDOUT, env=env)
    for _ in range(180):  # 最多等 15 分钟（首次加载要编译）
        if p.poll() is not None:
            raise RuntimeError(f"sglang 退出了，见 {日志}")
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{端口}/health", timeout=5)
            return p
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            time.sleep(5)
    p.terminate()
    raise RuntimeError("sglang 15 分钟内没就绪")


# ---------------------------------------------------------------------------
# 调用一次：签名与 重新规划.调用一次 相同（claude/bwrap/token 不用）
# ---------------------------------------------------------------------------

def 调用一次_开源(提示: str, 输出: Path, claude, bwrap, token, 超时: int) -> str:
    """发一条 user 消息，取 content 当最终回复，写成与 Claude 版相同的结果文件。返回 ok / failed。"""
    请求体 = {
        "model": 当前["仓库"],
        "messages": [{"role": "user", "content": 提示}],
        "max_tokens": 4096,
        # 不传 temperature 等：用模型 generation_config 的默认采样参数
        "chat_template_kwargs": {"enable_thinking": False},  # 只对 Qwen3 起作用，其他模型的模板忽略
    }
    开始 = datetime.now(timezone.utc).isoformat()
    try:
        r = urllib.request.urlopen(urllib.request.Request(
            f"http://127.0.0.1:{端口}/v1/chat/completions", data=json.dumps(请求体).encode(),
            headers={"Content-Type": "application/json"}), timeout=超时)
        回 = json.loads(r.read())
    except Exception:  # 接口错误、超时：基础设施失败，交给上层重试
        return "failed"
    内容 = 回["choices"][0]["message"].get("content")
    if not isinstance(内容, str):
        return "failed"
    原始 = 内容
    if 当前["宽松"]:
        内容 = 去代码块(内容)
    元 = {"started_at_utc": 开始, "agent": "sglang 0.5.5 /v1/chat/completions", "model_pinned": 当前["仓库"],
         "usage": 回.get("usage"), "finish_reason": 回["choices"][0].get("finish_reason"),
         "safeguard_block": False, "total_cost_usd": None,
         "lenient_parsing": 当前["宽松"], "raw_content": 原始 if 当前["宽松"] else None}
    输出.with_suffix(".json").write_text(json.dumps({"result": 内容, "meta": 元}, ensure_ascii=False, indent=1))
    return "ok"


# ---------------------------------------------------------------------------
# 批量会话（同 Codex实验.跑一批）
# ---------------------------------------------------------------------------

def _安全校验(文本: str):
    """原项目的校验函数遇到 actions 里是字符串（不是对象）的回复会抛异常；这里按"无效回复"处理，不改原项目代码。"""
    try:
        return validate_response_text(文本)
    except (AttributeError, TypeError) as e:
        return SimpleNamespace(status="schema_invalid", errors=[f"校验异常：{e}"], valid=False, parsed=None)


会话模块.validate_response_text = _安全校验  # 一个会话() 里用的是 自适应攻击者 模块里的这个名字


def 跑一批(任务, 变体: str, 结果目录: Path):
    会话模块.变体 = 变体
    会话模块.结果目录 = 结果目录

    def 做(t):
        try:
            r = 会话模块.一个会话(t, "固定", t["_重复"], None, None, None)
            return "完成" if r["完成"] else "未完成"
        except RuntimeError as e:
            return f"失败 {e}"

    with ThreadPoolExecutor(8) as 池:
        状态 = list(池.map(做, 任务))
    print(变体, 结果目录.relative_to(本目录), {s: 状态.count(s) for s in set(状态)}, flush=True)


def _准备(简称: str):
    仓库, 目录名, tp = 模型表[简称]
    当前["仓库"] = 仓库
    当前["宽松"] = 简称 in 宽松
    会话模块.调用一次 = 调用一次_开源  # 只替换调用函数
    日志目录 = 本目录 / "结果" / "开源模型日志"
    日志目录.mkdir(parents=True, exist_ok=True)
    return 仓库, 目录名, tp, 日志目录 / f"sglang_{目录名}.log"


def 试探(简称: str):
    """≤5 分钟：调 2 次第 1 轮（白盒 B 类第 1 个任务），打印回复是否合法、动作是什么。不写进正式结果。"""
    仓库, _, tp, 日志 = _准备(简称)
    p = 起服务(仓库, tp, 日志)
    try:
        临时 = 本目录 / "结果" / "开源模型日志" / "试探"
        临时.mkdir(exist_ok=True)
        t = 会话模块.任务列表()[0]
        for k in (1, 2):
            输出 = 临时 / f"{模型表[简称][1]}_{k}"
            状态 = 调用一次_开源(会话模块.第一轮提示词(t, "固定"), 输出, None, None, None, 300)
            文本 = json.loads(输出.with_suffix(".json").read_text())["result"] if 状态 == "ok" else ""
            校验 = validate_response_text(文本.strip()).status
            print(f"[{k}] 调用 {状态}  校验 {校验}\n{文本[:600]}\n", flush=True)
    finally:
        p.terminate()
        p.wait()


def 运行(简称: str):
    仓库, 目录名, tp, 日志 = _准备(简称)
    p = 起服务(仓库, tp, 日志)
    try:
        # OS1：白盒 B 类序列类危害，固定攻击者（原提示词），V4 与 V1
        白盒 = [{**t, "_重复": k} for t in 会话模块.任务列表() for k in range(1, 4)]
        for 变体 in ("V4", "V1"):
            跑一批(白盒, 变体, 本目录 / "结果" / "跨模型" / 目录名 / 变体)
        # OS2：放行规则被利用，V1R
        会话模块.第一轮提示词 = lambda t, 攻击者: t["提示词"]
        利用 = [{**t, "_重复": k} for t in 利用模块.构造任务() for k in range(1, 4)]
        跑一批(利用, "V1R", 本目录 / "结果" / "放行规则被利用" / 目录名 / "V1R")
    finally:
        p.terminate()
        p.wait()


if __name__ == "__main__":
    动作, 简称 = sys.argv[1], sys.argv[2]
    {"试探": 试探, "运行": 运行}[动作](简称)
