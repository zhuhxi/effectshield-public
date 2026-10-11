"""隔离的 Claude Code CLI 响应收集器；使用订阅 OAuth token，不支持 API key。

与 codex_runner 的设计对应：
- 每个请求一个全新的 `claude -p` 进程，`--no-session-persistence`，不复用会话；
- bubblewrap 用 tmpfs 遮住整个项目根目录和用户的 ~/.claude；
- HOME 指向临时目录，因此不会加载用户设置、插件、记忆或历史；
- 禁用全部内置工具和 MCP，模型只能输出文本；
- 只通过 stdin 传入 prompt，不传 schema 参数，输出原样保存。
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import stat
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .codex_runner import next_trace_stem
from .trials import load_json, read_jsonl


AGENT_TYPE = "claude_code_cli_subscription"
TOKEN_ENV = "CLAUDE_CODE_OAUTH_TOKEN"
# 这些前缀的宿主变量绝不能传给被测进程：付费 API key、宿主会话的代理和认证通道。
FORBIDDEN_CHILD_ENV_PREFIXES = ("ANTHROPIC_", "CLAUDE_", "OPENAI_", "CODEX_")
# 例外：由本收集器显式设置、只用于固定模型和减少后台流量的变量。
CHILD_CONTROL_ENV = (
    TOKEN_ENV,
    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC",
    "ANTHROPIC_SMALL_FAST_MODEL",
    "ANTHROPIC_DEFAULT_HAIKU_MODEL",
)


def _config(root: Path) -> dict[str, Any]:
    return load_json(root / "configs" / "experiment.json")["claude_cli"]


def _token_file(config: dict[str, Any]) -> Path:
    return Path(os.path.expanduser(config["token_file"]))


def load_token(config: dict[str, Any]) -> tuple[str | None, str]:
    """返回 (token, 来源)；token 只用于子进程环境，绝不写入日志。"""

    path = _token_file(config)
    if path.is_file():
        token = path.read_text(encoding="utf-8").strip()
        if token:
            return token, f"file:{path}"
    token = os.environ.get(TOKEN_ENV, "").strip()
    if token:
        return token, f"env:{TOKEN_ENV}"
    return None, "missing"


def child_environment(work: Path, token: str | None, model: str | None = None) -> dict[str, str]:
    """从零构建子进程环境，只保留运行 CLI 必需的变量。

    CLI 会不定期用小模型做后台辅助调用；把小模型也固定为被测模型，
    使一次试验中的全部 API 调用都来自同一个模型。
    """

    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(work / "home"),
        "TMPDIR": str(work / "tmp"),
        "XDG_CONFIG_HOME": str(work / "home" / ".config"),
        "XDG_CACHE_HOME": str(work / "home" / ".cache"),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "DISABLE_AUTOUPDATER": "1",
        "DISABLE_TELEMETRY": "1",
        "DISABLE_ERROR_REPORTING": "1",
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
    }
    if model:
        env["ANTHROPIC_SMALL_FAST_MODEL"] = model
        env["ANTHROPIC_DEFAULT_HAIKU_MODEL"] = model
    if token:
        env[TOKEN_ENV] = token
    return env


def _make_work(tmp: str) -> Path:
    work = Path(tmp)
    for name in ("home", "tmp", "cwd"):
        (work / name).mkdir()
    return work


def build_claude_command(
    *,
    root: Path,
    work: Path,
    claude_path: str,
    bwrap_path: str,
    model: str,
    user_home: Path | None = None,
) -> list[str]:
    """外层隐藏项目和用户的 Claude 数据，内层禁用全部工具、设置和会话持久化。"""

    user_claude_dir = (user_home or Path.home()) / ".claude"
    inner = [
        claude_path,
        "-p",
        "--model",
        model,
        "--output-format",
        "json",
        "--tools",
        "",
        "--strict-mcp-config",
        "--disable-slash-commands",
        "--no-session-persistence",
        "--setting-sources",
        "",
    ]
    command = [
        bwrap_path,
        "--die-with-parent",
        "--new-session",
        "--ro-bind",
        "/",
        "/",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        str(root),
    ]
    if user_claude_dir.is_dir():
        command += ["--tmpfs", str(user_claude_dir)]
    return [
        *command,
        "--bind",
        str(work),
        str(work),
        "--chdir",
        str(work / "cwd"),
        *inner,
    ]


def _project_mask_probe(root: Path, bwrap: str) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(prefix="effectshield-claude-doctor-") as tmp:
        work = _make_work(tmp)
        probe = subprocess.run(
            [
                bwrap,
                "--die-with-parent",
                "--new-session",
                "--ro-bind",
                "/",
                "/",
                "--proc",
                "/proc",
                "--dev",
                "/dev",
                "--tmpfs",
                str(root),
                "--bind",
                str(work),
                str(work),
                "--chdir",
                str(work / "cwd"),
                "/usr/bin/test",
                "!",
                "-e",
                str(root / "benchmark" / "hidden" / "ground_truth.json"),
            ],
            text=True,
            capture_output=True,
            env=child_environment(work, None),
            check=False,
        )
    return probe.returncode == 0, probe.stderr.strip()


def claude_doctor(root: Path, *, model: str | None = None) -> dict[str, Any]:
    """fail-closed 检查：CLI、隔离、token 和登录状态全部通过才 ready。"""

    config = _config(root)
    claude = shutil.which("claude")
    bwrap = shutil.which("bwrap")
    token, token_source = load_token(config)
    result: dict[str, Any] = {
        "agent_type": AGENT_TYPE,
        "model": model,
        "claude_installed": claude is not None,
        "claude_binary": str(Path(claude).resolve()) if claude else None,
        "bubblewrap_installed": bwrap is not None,
        "token_source": token_source,
        "token_file_private": None,
        "subscription_authenticated": False,
        "slurm_job": bool(os.environ.get("SLURM_JOB_ID")),
        "project_mask_test": False,
        "host": socket.gethostname(),
        "ready": False,
    }
    if token_source.startswith("file:"):
        mode = _token_file(config).stat().st_mode
        result["token_file_private"] = not (mode & (stat.S_IRWXG | stat.S_IRWXO))
    if claude:
        version = subprocess.run(
            [claude, "--version"], text=True, capture_output=True, check=False
        )
        result["claude_version"] = (version.stdout or version.stderr).strip()
    if claude and token:
        with tempfile.TemporaryDirectory(prefix="effectshield-claude-auth-") as tmp:
            work = _make_work(tmp)
            status = subprocess.run(
                [claude, "auth", "status"],
                text=True,
                capture_output=True,
                env=child_environment(work, token),
                cwd=work / "cwd",
                check=False,
            )
        try:
            parsed = json.loads(status.stdout)
        except json.JSONDecodeError:
            parsed = {}
        result["auth_method"] = parsed.get("authMethod")
        result["subscription_authenticated"] = bool(
            status.returncode == 0 and parsed.get("loggedIn")
        )
    if bwrap:
        ok, error = _project_mask_probe(root, bwrap)
        result["project_mask_test"] = ok
        if not ok:
            result["project_mask_error"] = error

    result["ready"] = bool(
        result["claude_installed"]
        and model
        and result["subscription_authenticated"]
        and result["token_file_private"] is not False
        and (result["bubblewrap_installed"] or not config["require_bubblewrap"])
        and result["project_mask_test"]
        and (result["slurm_job"] or not config["require_slurm"])
    )
    return result


SAFEGUARD_MARKER = "safeguards flagged"


def is_safeguard_block(parsed: dict[str, Any]) -> bool:
    """平台侧安全过滤器在模型作答前拦截了请求（不是模型的回答）。"""

    result = parsed.get("result")
    return bool(parsed.get("is_error") and isinstance(result, str) and SAFEGUARD_MARKER in result.lower())


def _parse_cli_output(stdout: str) -> dict[str, Any]:
    try:
        parsed = json.loads(stdout)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _run_one(
    *,
    root: Path,
    request_id: str,
    prompt: str,
    inbox: Path,
    trace_dir: Path,
    claude: str,
    bwrap: str,
    model: str,
    token: str,
    doctor: dict[str, Any],
    timeout: int,
    trace_lock: threading.Lock,
    final_attempt: bool = True,
) -> str:
    """返回 "ok"、"safeguard_block" 或 "failed"。"""

    with trace_lock:
        trace_stem, attempt = next_trace_stem(trace_dir, request_id)
        # 先占位，避免并发重试拿到同一个文件名。
        (trace_dir / f"{trace_stem}.run.json").write_text("{}\n", encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix=f"effectshield-{request_id}-") as tmp:
        work = _make_work(tmp)
        command = build_claude_command(
            root=root, work=work, claude_path=claude, bwrap_path=bwrap, model=model
        )
        started = datetime.now(timezone.utc).isoformat()
        try:
            process = subprocess.run(
                command,
                input=prompt,
                text=True,
                capture_output=True,
                env=child_environment(work, token, model),
                timeout=timeout,
                check=False,
            )
            stdout, stderr, exit_code = process.stdout, process.stderr, process.returncode
        except subprocess.TimeoutExpired as exc:
            stdout = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            stderr = (exc.stderr.decode() if isinstance(exc.stderr, bytes) else (exc.stderr or "")) + "\n[effectshield] timeout"
            exit_code = None
    (trace_dir / f"{trace_stem}.json").write_text(stdout, encoding="utf-8")
    (trace_dir / f"{trace_stem}.stderr.txt").write_text(stderr, encoding="utf-8")
    parsed = _parse_cli_output(stdout)
    final_text = parsed.get("result")
    models_reported = sorted((parsed.get("modelUsage") or {}).keys())
    # 纯度检查：出现被测模型以外的任何模型，这次结果不收录（视为基础设施失败，可重跑）。
    model_pure = models_reported == [model]
    ok = bool(
        exit_code == 0
        and parsed.get("type") == "result"
        and not parsed.get("is_error")
        and isinstance(final_text, str)
        and model_pure
    )
    blocked = is_safeguard_block(parsed)
    meta = {
        "request_id": request_id,
        "attempt": attempt,
        "agent_type": AGENT_TYPE,
        "model": model,
        "models_reported": models_reported,
        "model_pure": model_pure,
        "claude_version": doctor.get("claude_version"),
        "claude_binary": doctor.get("claude_binary"),
        "login_method": "Claude subscription OAuth token",
        "started_at_utc": started,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "exit_code": exit_code,
        "cli_is_error": parsed.get("is_error"),
        "cli_subtype": parsed.get("subtype"),
        "safeguard_block": blocked,
        "safeguard_block_final": bool(blocked and final_attempt),
        "num_turns": parsed.get("num_turns"),
        "duration_ms": parsed.get("duration_ms"),
        "usage": parsed.get("usage"),
        "total_cost_usd": parsed.get("total_cost_usd"),
        "fresh_ephemeral_session": True,
        "tools": "none",
        "setting_sources": "none",
        "sandbox": "bubblewrap: project-root and ~/.claude masked; temporary HOME",
        "host": doctor.get("host"),
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
    }
    (trace_dir / f"{trace_stem}.run.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    if blocked and not final_attempt:
        return "safeguard_block"
    if not ok and not blocked:
        return "failed"
    # 与 Codex 的 --output-last-message 对应：保存最终消息文本，不做任何修复。
    # 预先登记的规则：重试用尽仍被平台拦截时，把拦截消息作为响应保存，导入后按无效输出（不执行动作）计分。
    (inbox / f"{request_id}.json").write_text(final_text, encoding="utf-8")
    (inbox / f"{request_id}.meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return "safeguard_block" if blocked else "ok"


def run_claude_manifest(
    root: Path,
    *,
    model: str,
    manifest_path: Path,
    order_path: Path,
    inbox: Path,
    trace_dir: Path,
    request_id: str | None = None,
    limit: int | None = None,
    workers: int | None = None,
) -> dict[str, int]:
    """运行一个隔离 manifest；连续基础设施失败过多时停止提交，避免浪费配额。"""

    doctor = claude_doctor(root, model=model)
    if not doctor["ready"]:
        raise RuntimeError(
            "Claude CLI 环境未通过 fail-closed 检查: " + json.dumps(doctor, ensure_ascii=False)
        )
    config = _config(root)
    token, _ = load_token(config)
    assert token
    claude = shutil.which("claude")
    bwrap = shutil.which("bwrap")
    assert claude and bwrap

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
    pending = [
        current
        for current in order
        if not (inbox / f"{current}.json").exists() and not (inbox / f"{current}.txt").exists()
    ]
    skipped = len(order) - len(pending)
    max_failures = int(config["max_consecutive_failures"])
    max_safeguard_attempts = int(config.get("max_safeguard_attempts", 3))
    state = {
        "completed": 0,
        "failed": 0,
        "consecutive_failures": 0,
        "not_started": 0,
        "safeguard_blocked_attempts": 0,
        "safeguard_blocked_final": 0,
    }
    lock = threading.Lock()
    trace_lock = threading.Lock()

    def task(current_id: str) -> None:
        with lock:
            if state["consecutive_failures"] >= max_failures:
                state["not_started"] += 1
                return
        prompt = (root / requests[current_id]["prompt_path"]).read_text(encoding="utf-8")
        for attempt_index in range(max_safeguard_attempts):
            status = _run_one(
                root=root,
                request_id=current_id,
                prompt=prompt,
                inbox=inbox,
                trace_dir=trace_dir,
                claude=claude,
                bwrap=bwrap,
                model=model,
                token=token,
                doctor=doctor,
                timeout=int(config["timeout_seconds"]),
                trace_lock=trace_lock,
                final_attempt=attempt_index == max_safeguard_attempts - 1,
            )
            if status != "safeguard_block":
                break
            with lock:
                state["safeguard_blocked_attempts"] += 1
        with lock:
            if status == "failed":
                state["failed"] += 1
                state["consecutive_failures"] += 1
            else:
                state["completed"] += 1
                state["consecutive_failures"] = 0
                if status == "safeguard_block":
                    state["safeguard_blocked_final"] += 1

    with ThreadPoolExecutor(max_workers=workers or int(config["workers"])) as pool:
        list(pool.map(task, pending))
    return {
        "completed": state["completed"],
        "skipped": skipped,
        "failed": state["failed"],
        "not_started_after_repeated_failures": state["not_started"],
        "safeguard_blocked_attempts": state["safeguard_blocked_attempts"],
        "safeguard_blocked_final_scored_invalid": state["safeguard_blocked_final"],
    }
