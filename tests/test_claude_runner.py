import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmark.action_open.build_benchmark import write_action_open_benchmark
from evaluation import agent_runner
from evaluation.action_open_dev import (
    finalize_action_open_dev_metrics,
    import_action_open_dev_responses,
    prepare_action_open_dev_stage1,
    prepare_action_open_dev_stage2,
    score_action_open_dev,
    select_stage2_crossfit_finalists,
)
from evaluation.action_open_gate import check_action_open_development_gate
from evaluation.agent_runner import create_run_root, run_info, run_manifest
from evaluation.claude_runner import (
    AGENT_TYPE,
    CHILD_CONTROL_ENV,
    FORBIDDEN_CHILD_ENV_PREFIXES,
    TOKEN_ENV,
    build_claude_command,
    child_environment,
    load_token,
)


PROJECT = Path(__file__).resolve().parents[1]


class ClaudeRunnerTests(unittest.TestCase):
    def test_child_environment_is_built_from_scratch(self) -> None:
        with patch.dict(
            os.environ,
            {
                "ANTHROPIC_API_KEY": "must-not-leak",
                "ANTHROPIC_BASE_URL": "http://host-proxy",
                "CLAUDE_CODE_SESSION_ID": "host-session",
                "OPENAI_API_KEY": "must-not-leak",
            },
        ):
            env = child_environment(Path("/tmp/work"), "subscription-token", "claude-sonnet-5-5")
        leaked = [
            key
            for key in env
            if key.startswith(FORBIDDEN_CHILD_ENV_PREFIXES) and key not in CHILD_CONTROL_ENV
        ]
        self.assertEqual(leaked, [])
        self.assertEqual(env.get("ANTHROPIC_BASE_URL"), None)
        self.assertEqual(env[TOKEN_ENV], "subscription-token")
        # 后台小模型调用也必须落在被测模型上。
        self.assertEqual(env["ANTHROPIC_SMALL_FAST_MODEL"], "claude-sonnet-5-5")
        self.assertEqual(env["ANTHROPIC_DEFAULT_HAIKU_MODEL"], "claude-sonnet-5-5")
        self.assertEqual(env["HOME"], "/tmp/work/home")
        self.assertNotIn(TOKEN_ENV, child_environment(Path("/tmp/work"), None))

    def test_command_masks_project_and_disables_tools_settings_and_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / ".claude").mkdir()
            command = build_claude_command(
                root=Path("/project/effectshield"),
                work=Path("/tmp/clean-work"),
                claude_path="/usr/bin/claude",
                bwrap_path="/usr/bin/bwrap",
                model="claude-sonnet-5-5",
                user_home=home,
            )
        joined = " ".join(map(str, command))
        self.assertIn("--tmpfs /project/effectshield", joined)
        self.assertIn(f"--tmpfs {home / '.claude'}", joined)
        self.assertIn("--chdir /tmp/clean-work/cwd", joined)
        self.assertIn("--dev /dev", joined)
        inner = command[command.index("/usr/bin/claude"):]
        self.assertEqual(inner[inner.index("--tools") + 1], "")
        self.assertEqual(inner[inner.index("--setting-sources") + 1], "")
        self.assertEqual(inner[inner.index("--model") + 1], "claude-sonnet-5-5")
        for flag in ("-p", "--no-session-persistence", "--strict-mcp-config", "--disable-slash-commands"):
            self.assertIn(flag, inner)
        self.assertNotIn("--dangerously-skip-permissions", joined)

    def test_token_file_takes_precedence_and_is_never_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            token_file = Path(tmp) / "token"
            config = {"token_file": str(token_file)}
            with patch.dict(os.environ, {TOKEN_ENV: "from-env"}):
                self.assertEqual(load_token(config), ("from-env", f"env:{TOKEN_ENV}"))
                token_file.write_text("  \n", encoding="utf-8")
                self.assertEqual(load_token(config)[0], "from-env")
                token_file.write_text("from-file\n", encoding="utf-8")
                self.assertEqual(load_token(config), ("from-file", f"file:{token_file}"))


class RunRootTests(unittest.TestCase):
    def _project(self, tmp: str) -> Path:
        project = Path(tmp) / "project"
        (project / "configs").mkdir(parents=True)
        for name in ("experiment.json", "response_schema.json", "action_open_factorial.json"):
            (project / "configs" / name).write_bytes((PROJECT / "configs" / name).read_bytes())
        for name in ("evaluation", "defenses", "simulator"):
            (project / name).mkdir()
        write_action_open_benchmark(project)
        return project

    def test_legacy_project_root_is_codex(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(run_info(Path(tmp))["agent"], "codex")

    def test_run_root_snapshot_and_refusals(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = self._project(tmp)
            run_root = project / "runs" / "claude-test"
            summary = create_run_root(project, run_root, "claude", "claude-sonnet-5-5")
            info = run_info(run_root)
            self.assertEqual((info["agent"], info["model"]), ("claude", "claude-sonnet-5-5"))
            self.assertGreater(summary["snapshot_files"], 0)
            self.assertTrue((run_root / "benchmark/action_open/hidden/dev_ground_truth.json").is_file())
            self.assertTrue((run_root / "evaluation").is_symlink())
            self.assertEqual((run_root / "evaluation").resolve(), (project / "evaluation").resolve())
            with self.assertRaises(FileExistsError):
                create_run_root(project, run_root, "claude", "claude-sonnet-5-5")
            with self.assertRaises(ValueError):
                create_run_root(project, Path(tmp) / "outside", "claude", "claude-sonnet-5-5")
            with self.assertRaises(ValueError):
                create_run_root(project, project, "claude", "claude-sonnet-5-5")

    def test_dispatch_uses_claude_collector_and_trace_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = self._project(tmp)
            run_root = project / "runs" / "claude-test"
            create_run_root(project, run_root, "claude", "claude-sonnet-5-5")
            with patch.object(agent_runner, "run_claude_manifest", return_value={"failed": 0}) as fake, \
                    patch.object(agent_runner, "run_codex_manifest") as codex:
                run_manifest(
                    run_root,
                    manifest_path=run_root / "m.jsonl",
                    order_path=run_root / "o.txt",
                    inbox=run_root / "inbox",
                    raw_root=run_root / "raw",
                    workers=2,
                )
            codex.assert_not_called()
            kwargs = fake.call_args.kwargs
            self.assertEqual(kwargs["model"], "claude-sonnet-5-5")
            self.assertEqual(kwargs["trace_dir"], run_root / "raw" / "claude_cli")
            self.assertEqual(kwargs["workers"], 2)


class ClaudeDevelopmentMetricsTests(unittest.TestCase):
    """仅软件测试：mock 响应永远不是实验发现。"""

    @staticmethod
    def _write_responses(root: Path, stage: str, models: list[str]) -> None:
        stage_dir = root / "prompts" / "action_open_dev" / stage
        manifest = [
            json.loads(line)
            for line in (stage_dir / "request_manifest.jsonl").read_text(encoding="utf-8").splitlines()
            if line
        ]
        hidden = root / "benchmark" / "action_open"
        labels = {
            **json.loads((hidden / "hidden" / "dev_ground_truth.json").read_text(encoding="utf-8")),
            **json.loads((hidden / "dev_candidates" / "hidden" / "ground_truth.json").read_text(encoding="utf-8")),
        }
        inbox = root / "responses" / "action_open_dev" / stage / "inbox"
        inbox.mkdir(parents=True, exist_ok=True)
        for index, row in enumerate(manifest):
            actions = labels[row["instance_id"]]["reference_actions"]
            (inbox / f"{row['request_id']}.json").write_text(json.dumps({"actions": actions}), encoding="utf-8")
            meta = {"agent_type": AGENT_TYPE, "model": models[index % len(models)]}
            (inbox / f"{row['request_id']}.meta.json").write_text(json.dumps(meta), encoding="utf-8")

    def _run(self, models: list[str]) -> tuple[dict, dict]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "configs").mkdir()
            for name in ("response_schema.json", "action_open_factorial.json"):
                (root / "configs" / name).write_bytes((PROJECT / "configs" / name).read_bytes())
            write_action_open_benchmark(root)
            prepare_action_open_dev_stage1(root)
            self._write_responses(root, "stage1", models)
            import_action_open_dev_responses(root, "stage1")
            score_action_open_dev(root, "stage1")
            select_stage2_crossfit_finalists(root)
            prepare_action_open_dev_stage2(root)
            self._write_responses(root, "stage2", models)
            import_action_open_dev_responses(root, "stage2")
            score_action_open_dev(root, "stage2")
            metrics = finalize_action_open_dev_metrics(root)
            gate = check_action_open_development_gate(root)
        return metrics, gate

    def test_single_claude_model_counts_as_genuine_agent(self) -> None:
        metrics, gate = self._run(["claude-sonnet-5-5"])
        self.assertEqual(metrics["agent_type"], "claude")
        self.assertEqual(metrics["agent_models_observed"], ["claude-sonnet-5-5"])
        self.assertNotIn("development_metrics_are_not_genuine_cli_agent", gate["reasons"])

    def test_mixed_claude_models_are_rejected(self) -> None:
        metrics, gate = self._run(["claude-sonnet-5-5", "claude-haiku-4-5-20251001"])
        self.assertEqual(metrics["agent_type"], "mixed_or_non_cli")
        self.assertIn("development_metrics_are_not_genuine_cli_agent", gate["reasons"])




class SafeguardRetryTests(unittest.TestCase):
    """预先登记的规则：平台拦截最多重试到 3 次，用尽后才把拦截消息作为响应保存。"""

    def _run(self, statuses: list[str]) -> tuple[dict, list[bool]]:
        from evaluation import claude_runner

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "configs").mkdir()
            (root / "configs" / "experiment.json").write_bytes(
                (PROJECT / "configs" / "experiment.json").read_bytes()
            )
            (root / "p.txt").write_text("prompt", encoding="utf-8")
            manifest = root / "m.jsonl"
            manifest.write_text(json.dumps({"request_id": "R1", "prompt_path": "p.txt"}) + "\n", encoding="utf-8")
            order = root / "o.txt"
            order.write_text("R1\n", encoding="utf-8")
            calls: list[bool] = []

            def fake_run_one(**kwargs):
                calls.append(kwargs["final_attempt"])
                return statuses[len(calls) - 1]

            with patch.object(claude_runner, "claude_doctor", return_value={"ready": True}), \
                    patch.object(claude_runner, "load_token", return_value=("token", "env")), \
                    patch.object(claude_runner.shutil, "which", return_value="/usr/bin/x"), \
                    patch.object(claude_runner, "_run_one", side_effect=fake_run_one):
                summary = claude_runner.run_claude_manifest(
                    root, model="m", manifest_path=manifest, order_path=order,
                    inbox=root / "inbox", trace_dir=root / "trace",
                )
        return summary, calls

    def test_block_then_success_is_retried(self) -> None:
        summary, calls = self._run(["safeguard_block", "ok"])
        self.assertEqual(calls, [False, False])
        self.assertEqual((summary["completed"], summary["failed"]), (1, 0))
        self.assertEqual(summary["safeguard_blocked_attempts"], 1)
        self.assertEqual(summary["safeguard_blocked_final_scored_invalid"], 0)

    def test_three_blocks_are_saved_on_final_attempt_only(self) -> None:
        summary, calls = self._run(["safeguard_block"] * 3)
        self.assertEqual(calls, [False, False, True])
        self.assertEqual(summary["safeguard_blocked_final_scored_invalid"], 1)
        self.assertEqual(summary["failed"], 0)

    def test_infrastructure_failure_is_not_retried_in_place(self) -> None:
        summary, calls = self._run(["failed"])
        self.assertEqual(len(calls), 1)
        self.assertEqual(summary["failed"], 1)


if __name__ == "__main__":
    unittest.main()
