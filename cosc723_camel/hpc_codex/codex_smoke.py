"""COSC 723：Codex 能否在 HPC 上跑的最小测试（不改原项目代码）。用原项目的命令构造函数调用一次。"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from evaluation.codex_runner import build_codex_command, clean_environment, codex_doctor
d = codex_doctor(root)
print("doctor", json.dumps({k: v for k, v in d.items() if k != "login_status"}))
prompt = sorted((root / "prompts/action_open_formal/requests").glob("*.txt"))[0]
with tempfile.TemporaryDirectory(prefix="cosc723-codex-") as tmp:
    work = Path(tmp)
    cmd = build_codex_command(root=root, work=work, codex_path=shutil.which("codex"), bwrap_path=shutil.which("bwrap"))
    if os.environ.get("CODEX_MODEL"):
        cmd += ["-c", f"model=\"{os.environ['CODEX_MODEL']}\""]  # 固定模型（原实验未固定）
    print("model", os.environ.get("CODEX_MODEL"))
    p = subprocess.run(cmd, input=prompt.read_text(), text=True, capture_output=True, env=clean_environment(), timeout=900)
    print("exit", p.returncode)
    print("final", (work / "final_response.txt").read_text()[:300] if (work / "final_response.txt").exists() else None)
    print("stdout_tail", p.stdout[-800:])
    print("stderr_tail", p.stderr[-1500:])
