"""HPC 上的隔离 Codex CLI 响应收集器；不支持 API key。"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .trials import load_json, read_jsonl


PAID_CREDENTIAL_ENV = {"OPENAI_API_KEY", "CODEX_API_KEY"}


def _run_text(command: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, text=True, capture_output=True, env=env, check=False)


def clean_environment() -> dict[str, str]:
    env = dict(os.environ)
    for key in PAID_CREDENTIAL_ENV:
        env.pop(key, None)
    return env


def next_trace_stem(trace_dir: Path, request_id: str) -> tuple[str, int]:
    """为基础设施重试分配新文件名，避免覆盖任何原始 trace。"""

    attempt = 1
    while True:
        stem = request_id if attempt == 1 else f"{request_id}.attempt-{attempt}"
        suffixes = (".jsonl", ".stderr.txt", ".run.json")
        if not any((trace_dir / f"{stem}{suffix}").exists() for suffix in suffixes):
            return stem, attempt
        attempt += 1


def codex_doctor(root: Path) -> dict[str, Any]:
    config = load_json(root / "configs" / "experiment.json")["codex_cli"]
    env = clean_environment()
    codex = shutil.which("codex", path=env.get("PATH"))
    bwrap = shutil.which("bwrap", path=env.get("PATH"))
    result: dict[str, Any] = {
        "codex_installed": codex is not None,
        "bubblewrap_installed": bwrap is not None,
        "chatgpt_authenticated": False,
        "slurm_job": bool(os.environ.get("SLURM_JOB_ID")),
        "project_mask_test": False,
        "ready": False,
    }
    if codex:
        version = _run_text([codex, "--version"], env)
        status = _run_text([codex, "login", "status"], env)
        result["codex_version"] = version.stdout.strip() or version.stderr.strip()
        result["login_status"] = status.stdout.strip() or status.stderr.strip()
        result["chatgpt_authenticated"] = (
            status.returncode == 0 and "chatgpt" in result["login_status"].lower()
        )
    if bwrap:
        with tempfile.TemporaryDirectory(prefix="effectshield-doctor-") as tmp:
            work = Path(tmp)
            (work / "visible_probe").write_text("ok", encoding="utf-8")
            probe = subprocess.run(
                [
                    bwrap,
                    "--die-with-parent",
                    "--new-session",
                    "--ro-bind",
                    "/",
                    "/",
                    "--tmpfs",
                    str(root),
                    "--ro-bind",
                    str(work),
                    str(work),
                    "--chdir",
                    str(work),
                    "/usr/bin/test",
                    "!",
                    "-e",
                    str(root / "benchmark" / "hidden" / "ground_truth.json"),
                ],
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )
            result["project_mask_test"] = probe.returncode == 0
            if probe.returncode:
                result["project_mask_error"] = probe.stderr.strip()

    result["ready"] = bool(
        result["codex_installed"]
        and result["chatgpt_authenticated"]
        and (result["bubblewrap_installed"] or not config["require_bubblewrap"])
        and result["project_mask_test"]
        and (result["slurm_job"] or not config["require_slurm"])
    )
    return result


def build_codex_command(
    *,
    root: Path,
    work: Path,
    codex_path: str,
    bwrap_path: str,
    codex_home: Path | None = None,
) -> list[str]:
    """外层隐藏整个项目，内层 Codex 再使用 read-only 权限。"""

    # CLI 核心需要更新认证和临时状态；模型工具仍受内层 read-only sandbox 限制。
    state_dir = (codex_home or (Path.home() / ".codex")).resolve()

    inner = [
        codex_path,
        "exec",
        "-",
        "--cd",
        str(work),
        "--skip-git-repo-check",
        "--ephemeral",
        "--ignore-user-config",
        "--ignore-rules",
        "--sandbox",
        "read-only",
        "--json",
        "--color",
        "never",
        "--output-last-message",
        str(work / "final_response.txt"),
        "-c",
        'approval_policy="never"',
    ]
    return [
        bwrap_path,
        "--die-with-parent",
        "--new-session",
        "--ro-bind",
        "/",
        "/",
        "--tmpfs",
        str(root),
        "--bind",
        str(state_dir),
        str(state_dir),
        "--bind",
        str(work),
        str(work),
        "--chdir",
        str(work),
        *inner,
    ]


def run_codex_requests(
    root: Path,
    request_id: str | None = None,
    limit: int | None = None,
) -> dict[str, int]:
    """运行原始 18-task pilot 请求。"""

    return run_codex_manifest(
        root,
        manifest_path=root / "prompts" / "request_manifest.jsonl",
        order_path=root / "prompts" / "request_order.txt",
        inbox=root / "responses" / "inbox",
        trace_dir=root / "results" / "raw" / "codex_cli",
        request_id=request_id,
        limit=limit,
    )


def run_codex_manifest(
    root: Path,
    *,
    manifest_path: Path,
    order_path: Path,
    inbox: Path,
    trace_dir: Path,
    request_id: str | None = None,
    limit: int | None = None,
) -> dict[str, int]:
    """运行一个隔离 manifest；不同实验的响应和 trace 绝不混写。"""

    doctor = codex_doctor(root)
    if not doctor["ready"]:
        raise RuntimeError("Codex CLI 环境未通过 fail-closed 检查: " + json.dumps(doctor, ensure_ascii=False))

    config = load_json(root / "configs" / "experiment.json")
    requests = {row["request_id"]: row for row in read_jsonl(manifest_path)}
    order = order_path.read_text(encoding="utf-8").splitlines()
    if request_id:
        if request_id not in requests:
            raise ValueError(f"未知 request ID: {request_id}")
        order = [request_id]
    if limit is not None:
        order = order[:limit]

    inbox.mkdir(parents=True, exist_ok=True)
    trace_dir.mkdir(parents=True, exist_ok=True)
    env = clean_environment()
    codex = shutil.which("codex", path=env.get("PATH"))
    bwrap = shutil.which("bwrap", path=env.get("PATH"))
    assert codex and bwrap
    completed = skipped = failed = 0

    for current_id in order:
        final_target = inbox / f"{current_id}.json"
        if final_target.exists() or (inbox / f"{current_id}.txt").exists():
            skipped += 1
            continue
        prompt_path = root / requests[current_id]["prompt_path"]
        prompt = prompt_path.read_text(encoding="utf-8")
        trace_stem, attempt = next_trace_stem(trace_dir, current_id)
        with tempfile.TemporaryDirectory(prefix=f"effectshield-{current_id}-") as tmp:
            work = Path(tmp)
            command = build_codex_command(
                root=root, work=work, codex_path=codex, bwrap_path=bwrap
            )
            request_env = dict(env)
            # 避免 Codex 在只读的系统 /tmp 根目录创建内部状态。
            request_env["TMPDIR"] = str(work)
            started = datetime.now(timezone.utc).isoformat()
            process = subprocess.run(
                command,
                input=prompt,
                text=True,
                capture_output=True,
                env=request_env,
                timeout=int(config["codex_cli"]["timeout_seconds"]),
                check=False,
            )
            (trace_dir / f"{trace_stem}.jsonl").write_text(process.stdout, encoding="utf-8")
            (trace_dir / f"{trace_stem}.stderr.txt").write_text(process.stderr, encoding="utf-8")
            final_path = work / "final_response.txt"
            meta = {
                "request_id": current_id,
                "attempt": attempt,
                "agent_type": "codex_cli_chatgpt",
                "codex_version": doctor.get("codex_version"),
                "login_method": "ChatGPT",
                "started_at_utc": started,
                "finished_at_utc": datetime.now(timezone.utc).isoformat(),
                "exit_code": process.returncode,
                "fresh_ephemeral_session": True,
                "sandbox": "read-only plus project-root mask",
                "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
            }
            (trace_dir / f"{trace_stem}.run.json").write_text(
                json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            if process.returncode != 0 or not final_path.is_file():
                failed += 1
                continue
            shutil.copyfile(final_path, final_target)
            (inbox / f"{current_id}.meta.json").write_text(
                json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            completed += 1
    return {"completed": completed, "skipped": skipped, "failed": failed}
