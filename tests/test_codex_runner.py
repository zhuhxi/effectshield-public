import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evaluation.codex_runner import build_codex_command, clean_environment, next_trace_stem


class CodexRunnerTests(unittest.TestCase):
    def test_paid_api_environment_is_removed(self) -> None:
        with patch.dict(
            os.environ,
            {"OPENAI_API_KEY": "must-not-leak", "CODEX_API_KEY": "must-not-leak"},
        ):
            env = clean_environment()
        self.assertNotIn("OPENAI_API_KEY", env)
        self.assertNotIn("CODEX_API_KEY", env)

    def test_command_is_ephemeral_read_only_and_masks_project(self) -> None:
        root = Path("/project/effectshield")
        command = build_codex_command(
            root=root,
            work=Path("/tmp/clean-work"),
            codex_path="/usr/bin/codex",
            bwrap_path="/usr/bin/bwrap",
            codex_home=Path("/home/test/.codex"),
        )
        joined = " ".join(map(str, command))
        self.assertIn("--tmpfs /project/effectshield", joined)
        self.assertIn("--bind /home/test/.codex /home/test/.codex", joined)
        self.assertIn("--bind /tmp/clean-work /tmp/clean-work", joined)
        self.assertIn("--ephemeral", command)
        self.assertIn("read-only", command)
        self.assertIn("--ignore-user-config", command)
        self.assertIn("--ignore-rules", command)
        self.assertNotIn("danger-full-access", joined)

    def test_retry_trace_names_are_append_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            trace_dir = Path(tmp)
            self.assertEqual(next_trace_stem(trace_dir, "REQ-1"), ("REQ-1", 1))
            (trace_dir / "REQ-1.stderr.txt").write_text("failure", encoding="utf-8")
            self.assertEqual(next_trace_stem(trace_dir, "REQ-1"), ("REQ-1.attempt-2", 2))


if __name__ == "__main__":
    unittest.main()
