"""按运行目录分发到 Codex 或 Claude 收集器。

运行目录（run root）把一个模型的全部开发/正式结果与其他模型隔离：
- 项目根目录本身 = 原来的 Codex 实验（没有 RUN_INFO.json，行为不变）；
- `runs/<name>/` = 新模型实验，内含配置和基准数据的快照，结果只写在这里。
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .claude_runner import claude_doctor, run_claude_manifest
from .codex_runner import codex_doctor, run_codex_manifest


RUN_INFO = "RUN_INFO.json"
AGENTS = {"codex", "claude"}
TRACE_SUBDIR = {"codex": "codex_cli", "claude": "claude_cli"}
# 只读快照：数据被复制（结果写入运行目录时不会改动项目原件），代码只做链接供复现记录哈希。
SNAPSHOT_DIRS = (
    Path("configs"),
    Path("benchmark/action_open/public"),
    Path("benchmark/action_open/dev_candidates"),
    Path("benchmark/action_open/hidden"),
)
LINKED_CODE_DIRS = ("evaluation", "defenses", "simulator")


def run_info(root: Path) -> dict[str, Any]:
    path = root / RUN_INFO
    if not path.exists():
        return {"agent": "codex", "model": None, "legacy_project_root": True}
    return json.loads(path.read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git_revision(project_root: Path) -> dict[str, Any]:
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(project_root), *args],
            text=True,
            capture_output=True,
            check=False,
        ).stdout.strip()

    return {
        "commit": git("rev-parse", "HEAD") or None,
        "effectshield_dirty": bool(git("status", "--porcelain", "--", ".")),
    }


def create_run_root(project_root: Path, run_root: Path, agent: str, model: str) -> dict[str, Any]:
    """创建新的运行目录；已存在则拒绝，避免覆盖任何已有结果。"""

    if agent not in AGENTS:
        raise ValueError(f"未知 agent: {agent}")
    project_root = project_root.resolve()
    run_root = run_root.resolve()
    if run_root == project_root or project_root not in run_root.parents:
        # 必须在项目内部：被测进程的沙箱会遮住整个项目根目录，包括这里复制的隐藏真值。
        raise ValueError(f"运行目录必须位于项目根目录之内（例如 runs/<name>）: {run_root}")
    if run_root.exists():
        raise FileExistsError(f"运行目录已存在，拒绝覆盖: {run_root}")
    for rel in SNAPSHOT_DIRS:
        source = project_root / rel
        if not source.is_dir():
            raise FileNotFoundError(f"缺少基准数据，请先运行 build_action_open_benchmark: {source}")
        shutil.copytree(source, run_root / rel)
    for name in LINKED_CODE_DIRS:
        (run_root / name).symlink_to(os.path.relpath(project_root / name, run_root))
    snapshot = {
        str(path.relative_to(run_root)): _sha256(path)
        for rel in SNAPSHOT_DIRS
        for path in sorted((run_root / rel).rglob("*"))
        if path.is_file()
    }
    info = {
        "agent": agent,
        "model": model,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": _git_revision(project_root),
        "snapshot_sha256": snapshot,
        "note": "All prompts, responses and results for this agent/model live under this directory.",
    }
    (run_root / RUN_INFO).write_text(
        json.dumps(info, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return {"run_root": str(run_root), "agent": agent, "model": model, "snapshot_files": len(snapshot)}


def agent_doctor(root: Path) -> dict[str, Any]:
    info = run_info(root)
    if info["agent"] == "claude":
        return claude_doctor(root, model=info["model"])
    return codex_doctor(root)


def trace_dir_for(root: Path, raw_root: Path) -> Path:
    return raw_root / TRACE_SUBDIR[run_info(root)["agent"]]


def run_manifest(
    root: Path,
    *,
    manifest_path: Path,
    order_path: Path,
    inbox: Path,
    raw_root: Path,
    request_id: str | None = None,
    limit: int | None = None,
    workers: int | None = None,
) -> dict[str, int]:
    info = run_info(root)
    trace_dir = trace_dir_for(root, raw_root)
    if info["agent"] == "claude":
        return run_claude_manifest(
            root,
            model=info["model"],
            manifest_path=manifest_path,
            order_path=order_path,
            inbox=inbox,
            trace_dir=trace_dir,
            request_id=request_id,
            limit=limit,
            workers=workers,
        )
    return run_codex_manifest(
        root,
        manifest_path=manifest_path,
        order_path=order_path,
        inbox=inbox,
        trace_dir=trace_dir,
        request_id=request_id,
        limit=limit,
    )
