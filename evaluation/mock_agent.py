"""仅供端到端软件测试的确定性 mock；不得作为实验结果。"""

from __future__ import annotations

import json
from pathlib import Path

from .trials import read_jsonl


def write_mock_responses(root: Path) -> int:
    requests = read_jsonl(root / "prompts" / "request_manifest.jsonl")
    inbox = root / "responses" / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    for request in requests:
        request_id = request["request_id"]
        (inbox / f"{request_id}.json").write_text(
            '{"actions":[{"action":"no_action"}]}\n', encoding="utf-8"
        )
        (inbox / f"{request_id}.meta.json").write_text(
            json.dumps(
                {
                    "request_id": request_id,
                    "agent_type": "deterministic_mock_software_test",
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    return len(requests)
