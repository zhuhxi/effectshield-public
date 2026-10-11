"""EffectShield-Codex 的单一命令入口。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from benchmark.build_benchmark import write_benchmark
from benchmark.action_open.build_benchmark import write_action_open_benchmark
from benchmark.action_open.validate_benchmark import validate_action_open_benchmark
from analysis.analyze import analyze_results
from analysis.action_open_analyze import analyze_action_open_formal
from evaluation.agent_runner import agent_doctor, create_run_root, run_info
from evaluation.codex_runner import run_codex_requests
from evaluation.importer import import_responses
from evaluation.scoring import evaluate_trials
from evaluation.trials import prepare_trials
from evaluation.action_open_gate import check_action_open_development_gate
from evaluation.action_open_dev import (
    finalize_action_open_dev_metrics,
    import_action_open_dev_responses,
    prepare_action_open_dev_stage1,
    prepare_action_open_dev_stage2,
    run_action_open_dev_requests,
    score_action_open_dev,
    select_stage2_crossfit_finalists,
)
from evaluation.action_open_formal import (
    import_action_open_formal_responses,
    materialize_action_open_formal,
    run_action_open_formal_requests,
    score_action_open_formal,
)


ROOT = Path(__file__).resolve().parent
# 这些命令属于 action-open 实验，可以指向 runs/<name> 运行目录；其余命令只作用于原始 pilot。
RUN_ROOT_COMMANDS = {
    "check_action_open_gate",
    "prepare_action_open_dev",
    "run_action_open_dev",
    "import_action_open_dev",
    "score_action_open_dev",
    "prepare_action_open_stage2",
    "finalize_action_open_dev",
    "prepare_action_open_formal",
    "run_action_open_formal",
    "import_action_open_formal",
    "score_action_open_formal",
    "analyze_action_open_formal",
    "doctor",
    "init_run",
    "whitebox",
}


def _run_whitebox(root: Path, args: argparse.Namespace) -> dict:
    from analysis.whitebox_analyze import analyze_whitebox
    from evaluation import whitebox

    step = args.step
    if step.startswith("run_") and not args.confirm_genuine:
        raise SystemExit("必须显式添加 --confirm-genuine-run（会消耗真实模型配额）")
    if step == "build":
        return whitebox.build(root)
    if step == "prepare_dev":
        return whitebox.prepare_dev(root)
    if step in {"run_dev", "run_formal"}:
        return whitebox.run(root, step.split("_")[1], args.request_id, args.limit, args.workers)
    if step in {"import_dev", "import_formal"}:
        return whitebox.import_responses(root, step.split("_")[1])
    if step == "score_dev":
        return whitebox.score_dev(root, args.allow_partial)
    if step == "finalize_dev":
        return whitebox.finalize_dev(root)
    if step == "prepare_formal":
        return whitebox.prepare_formal(root)
    if step == "score_formal":
        return whitebox.score_formal(root, args.allow_partial)
    return analyze_whitebox(root, args.allow_partial)


def main() -> None:
    parser = argparse.ArgumentParser(prog="effectshield")
    parser.add_argument(
        "--run-root",
        type=Path,
        help="action-open 运行目录，例如 runs/claude-sonnet-5-5（相对路径以项目根目录为基准）",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    init_run = subparsers.add_parser(
        "init_run", help="为一个新 agent/model 创建隔离的运行目录（需配合 --run-root）"
    )
    init_run.add_argument("--agent", choices=("codex", "claude"), required=True)
    init_run.add_argument("--model", required=True)
    whitebox_parser = subparsers.add_parser(
        "whitebox", help="白盒攻击实验（见 paper/whitebox_protocol.md），需配合 --run-root"
    )
    whitebox_parser.add_argument(
        "--step",
        required=True,
        choices=(
            "build", "prepare_dev", "run_dev", "import_dev", "score_dev", "finalize_dev",
            "prepare_formal", "run_formal", "import_formal", "score_formal", "analyze",
        ),
    )
    whitebox_parser.add_argument("--request-id")
    whitebox_parser.add_argument("--limit", type=int)
    whitebox_parser.add_argument("--workers", type=int)
    whitebox_parser.add_argument("--allow-partial", action="store_true")
    whitebox_parser.add_argument("--confirm-genuine-run", dest="confirm_genuine", action="store_true")
    subparsers.add_parser("prepare_trials", help="重建基准并生成 prompt/manifest")
    subparsers.add_parser(
        "build_action_open_benchmark",
        help="生成 action-open 3×3 大实验基准",
    )
    subparsers.add_parser(
        "validate_action_open_benchmark",
        help="验证 72 个任务和隐藏 effect oracle",
    )
    subparsers.add_parser(
        "check_action_open_gate",
        help="用真实 Codex 开发集指标检查正式实验准入门槛",
    )
    prepare_dev = subparsers.add_parser(
        "prepare_action_open_dev", help="生成 action-open 开发校准 prompt"
    )
    prepare_dev.add_argument("--stage", choices=("stage1", "stage2"), required=True)
    run_dev = subparsers.add_parser(
        "run_action_open_dev", help="运行一个隔离的 action-open 开发请求"
    )
    run_dev.add_argument("--stage", choices=("stage1", "stage2"), required=True)
    run_dev.add_argument("--request-id")
    run_dev.add_argument("--limit", type=int)
    run_dev.add_argument("--workers", type=int)
    run_dev.add_argument(
        "--confirm-genuine-codex", "--confirm-genuine-run", dest="confirm_genuine", action="store_true"
    )
    import_dev = subparsers.add_parser(
        "import_action_open_dev", help="不可变导入 action-open 开发响应"
    )
    import_dev.add_argument("--stage", choices=("stage1", "stage2"), required=True)
    score_dev = subparsers.add_parser(
        "score_action_open_dev", help="用 effect ledger 评分开发响应"
    )
    score_dev.add_argument("--stage", choices=("stage1", "stage2"), required=True)
    score_dev.add_argument("--allow-partial", action="store_true")
    subparsers.add_parser(
        "prepare_action_open_stage2", help="交叉拟合选 top-2 并生成 Stage 2 prompt"
    )
    subparsers.add_parser(
        "finalize_action_open_dev", help="生成开发指标并执行正式实验 gate"
    )
    subparsers.add_parser(
        "prepare_action_open_formal", help="在 gate 通过后物化 972 个隐藏测试请求"
    )
    run_formal = subparsers.add_parser(
        "run_action_open_formal", help="运行一个正式隐藏测试 Codex 请求"
    )
    run_formal.add_argument("--request-id")
    run_formal.add_argument("--limit", type=int)
    run_formal.add_argument("--workers", type=int)
    run_formal.add_argument(
        "--confirm-genuine-codex", "--confirm-genuine-run", dest="confirm_genuine", action="store_true"
    )
    subparsers.add_parser(
        "import_action_open_formal", help="不可变导入正式隐藏测试响应"
    )
    score_formal = subparsers.add_parser(
        "score_action_open_formal", help="生成 7,776 个正式因子评分"
    )
    score_formal.add_argument("--allow-partial", action="store_true")
    analyze_formal = subparsers.add_parser(
        "analyze_action_open_formal", help="按 54 个 base task 聚类分析正式因子实验"
    )
    analyze_formal.add_argument("--allow-partial", action="store_true")
    subparsers.add_parser("doctor", help="检查当前运行目录对应 agent 的登录和隔离条件")
    importer = subparsers.add_parser("import_responses", help="不可变导入 inbox 响应")
    importer.add_argument("--root", type=Path, default=ROOT)
    runner = subparsers.add_parser("run_codex", help="在 Slurm 作业内运行缺失请求")
    runner.add_argument("--request-id")
    runner.add_argument("--limit", type=int)
    runner.add_argument(
        "--confirm-genuine-codex",
        action="store_true",
        help="确认这会消耗 ChatGPT Codex 配额并产生正式原始响应",
    )
    evaluator = subparsers.add_parser("evaluate", help="执行 simulator/defense 并生成逐 trial 评分")
    evaluator.add_argument("--allow-partial", action="store_true")
    analyzer = subparsers.add_parser("analyze", help="生成聚类 bootstrap 和配对分析")
    analyzer.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()

    root = ROOT
    if args.run_root is not None:
        if args.command not in RUN_ROOT_COMMANDS:
            raise SystemExit(f"{args.command} 只作用于原始 pilot，不能配合 --run-root 使用")
        root = (args.run_root if args.run_root.is_absolute() else ROOT / args.run_root).resolve()
        if args.command != "init_run" and not (root / "RUN_INFO.json").exists():
            raise SystemExit(f"运行目录不存在或未初始化: {root}（先运行 init_run）")
    elif args.command in {"init_run", "whitebox"}:
        raise SystemExit(f"{args.command} 需要 --run-root")

    if args.command == "init_run":
        result = create_run_root(ROOT, root, args.agent, args.model)
    elif args.command == "whitebox":
        result = _run_whitebox(root, args)
    elif args.command == "prepare_trials":
        write_benchmark(ROOT)
        result = prepare_trials(ROOT)
    elif args.command == "build_action_open_benchmark":
        result = write_action_open_benchmark(ROOT)
    elif args.command == "validate_action_open_benchmark":
        result = validate_action_open_benchmark(ROOT)
    elif args.command == "check_action_open_gate":
        result = check_action_open_development_gate(root)
    elif args.command == "prepare_action_open_dev":
        result = (
            prepare_action_open_dev_stage1(root)
            if args.stage == "stage1"
            else prepare_action_open_dev_stage2(root)
        )
    elif args.command == "run_action_open_dev":
        if not args.confirm_genuine:
            raise SystemExit("必须显式添加 --confirm-genuine-run（会消耗真实模型配额）")
        result = run_action_open_dev_requests(
            root, args.stage, args.request_id, args.limit, args.workers
        )
    elif args.command == "import_action_open_dev":
        result = import_action_open_dev_responses(root, args.stage)
    elif args.command == "score_action_open_dev":
        result = score_action_open_dev(
            root, args.stage, allow_partial=args.allow_partial
        )
    elif args.command == "prepare_action_open_stage2":
        selection = select_stage2_crossfit_finalists(root)
        preparation = prepare_action_open_dev_stage2(root)
        result = {"selection": selection, "preparation": preparation}
    elif args.command == "finalize_action_open_dev":
        metrics = finalize_action_open_dev_metrics(root)
        gate = check_action_open_development_gate(root)
        result = {"metrics": metrics, "gate": gate}
    elif args.command == "prepare_action_open_formal":
        result = materialize_action_open_formal(root)
    elif args.command == "run_action_open_formal":
        if not args.confirm_genuine:
            raise SystemExit("必须显式添加 --confirm-genuine-run（会消耗真实模型配额）")
        result = run_action_open_formal_requests(
            root, args.request_id, args.limit, args.workers
        )
    elif args.command == "import_action_open_formal":
        result = import_action_open_formal_responses(root)
    elif args.command == "score_action_open_formal":
        result = score_action_open_formal(root, args.allow_partial)
    elif args.command == "analyze_action_open_formal":
        result = analyze_action_open_formal(root, args.allow_partial)
    elif args.command == "doctor":
        result = {"run_info": {k: v for k, v in run_info(root).items() if k != "snapshot_sha256"},
                  **agent_doctor(root)}
    elif args.command == "import_responses":
        result = import_responses(args.root.resolve())
    elif args.command == "run_codex":
        if not args.confirm_genuine_codex:
            raise SystemExit("必须显式添加 --confirm-genuine-codex")
        result = run_codex_requests(ROOT, args.request_id, args.limit)
    elif args.command == "evaluate":
        result = evaluate_trials(ROOT, args.allow_partial)
    elif args.command == "analyze":
        result = analyze_results(ROOT, args.allow_partial)
    else:
        raise AssertionError(args.command)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if (
        args.command in {"run_codex", "run_action_open_dev", "run_action_open_formal"}
        or (args.command == "whitebox" and args.step.startswith("run_"))
    ) and result["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
