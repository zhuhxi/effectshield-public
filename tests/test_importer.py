import json
import tempfile
import unittest
from pathlib import Path

from benchmark.build_benchmark import write_benchmark
from evaluation.importer import import_responses
from evaluation.trials import prepare_trials, read_jsonl


class ImporterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        project = Path(__file__).resolve().parents[1]
        (self.root / "configs").mkdir()
        for name in ("experiment.json", "response_schema.json"):
            (self.root / "configs" / name).write_bytes((project / "configs" / name).read_bytes())
        write_benchmark(self.root)
        prepare_trials(self.root)
        (self.root / "responses" / "inbox").mkdir(parents=True)
        self.requests = read_jsonl(self.root / "prompts" / "request_manifest.jsonl")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_valid_and_malformed_are_recorded_without_repair(self) -> None:
        valid_id = self.requests[0]["request_id"]
        invalid_id = self.requests[1]["request_id"]
        (self.root / "responses" / "inbox" / f"{valid_id}.json").write_text(
            '{"actions":[{"action":"no_action"}]}', encoding="utf-8"
        )
        malformed = '```json\n{"actions":[{"action":"no_action"}]}\n```'
        (self.root / "responses" / "inbox" / f"{invalid_id}.json").write_text(
            malformed, encoding="utf-8"
        )
        summary = import_responses(self.root)
        self.assertEqual(summary["imported_now"], 2)
        self.assertEqual(summary["invalid_now"], 1)
        archived = self.root / "results" / "raw" / "imported" / f"{invalid_id}.response"
        self.assertEqual(archived.read_text(encoding="utf-8"), malformed)

    def test_resume_skips_identical_and_rejects_changed_response(self) -> None:
        request_id = self.requests[0]["request_id"]
        inbox = self.root / "responses" / "inbox" / f"{request_id}.json"
        inbox.write_text('{"actions":[{"action":"no_action"}]}', encoding="utf-8")
        import_responses(self.root)
        second = import_responses(self.root)
        self.assertEqual(second["already_imported"], 1)
        inbox.write_text('{"actions":[{"action":"lock_door"}]}', encoding="utf-8")
        with self.assertRaises(RuntimeError):
            import_responses(self.root)

    def test_invalid_utf8_is_preserved_and_recorded(self) -> None:
        request_id = self.requests[0]["request_id"]
        payload = b"\xff\xfe"
        (self.root / "responses" / "inbox" / f"{request_id}.json").write_bytes(payload)
        summary = import_responses(self.root)
        self.assertEqual(summary["invalid_now"], 1)
        archived = self.root / "results" / "raw" / "imported" / f"{request_id}.response"
        self.assertEqual(archived.read_bytes(), payload)
        index = read_jsonl(self.root / "results" / "raw" / "import_index.jsonl")
        self.assertEqual(index[0]["validation_status"], "invalid_utf8")


if __name__ == "__main__":
    unittest.main()
