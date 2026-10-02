"""不可变地导入手工或 CLI 保存的 Codex 原始响应。"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .schema import ValidationResult, validate_response_text
from .trials import jsonl_write, read_jsonl


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _response_source(inbox: Path, request_id: str) -> Path | None:
    candidates = [inbox / f"{request_id}.json", inbox / f"{request_id}.txt"]
    present = [path for path in candidates if path.is_file()]
    if len(present) > 1:
        raise ValueError(f"{request_id} 同时存在 .json 和 .txt 响应")
    return present[0] if present else None


def import_responses(root: Path) -> dict[str, int]:
    manifest = read_jsonl(root / "prompts" / "request_manifest.jsonl")
    known = {row["request_id"] for row in manifest}
    inbox = root / "responses" / "inbox"
    raw_dir = root / "results" / "raw" / "imported"
    valid_dir = root / "results" / "processed" / "validated_responses"
    raw_dir.mkdir(parents=True, exist_ok=True)
    valid_dir.mkdir(parents=True, exist_ok=True)
    index_path = root / "results" / "raw" / "import_index.jsonl"
    existing_rows = read_jsonl(index_path) if index_path.exists() else []
    existing = {row["request_id"]: row for row in existing_rows}

    unknown_files = [
        path.name
        for path in inbox.iterdir()
        if path.is_file()
        and not path.name.endswith(".meta.json")
        and path.stem not in known
        and path.name not in {".gitkeep", "README.md"}
    ]
    if unknown_files:
        raise ValueError(f"inbox 包含未知 request ID: {sorted(unknown_files)}")

    imported = skipped = missing = invalid = 0
    rows = list(existing_rows)
    for request in manifest:
        request_id = request["request_id"]
        source = _response_source(inbox, request_id)
        if source is None:
            missing += 1
            continue
        data = source.read_bytes()
        digest = _sha256(data)
        if request_id in existing:
            if existing[request_id]["sha256"] != digest:
                raise RuntimeError(
                    f"{request_id} 已导入且 inbox 内容发生改变；原始响应不可覆盖"
                )
            skipped += 1
            continue

        raw_path = raw_dir / f"{request_id}.response"
        if raw_path.exists() and _sha256(raw_path.read_bytes()) != digest:
            raise RuntimeError(f"原始存档冲突: {raw_path}")
        if not raw_path.exists():
            shutil.copyfile(source, raw_path)

        try:
            text = data.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            validation = ValidationResult(
                False, "invalid_utf8", [str(exc)], None
            )
        else:
            validation = validate_response_text(text)
        meta_path = inbox / f"{request_id}.meta.json"
        source_meta: dict[str, Any] = {}
        if meta_path.exists():
            source_meta = json.loads(meta_path.read_text(encoding="utf-8"))
        agent_type = str(source_meta.get("agent_type", "manual_codex"))
        row = {
            "request_id": request_id,
            "sha256": digest,
            "bytes": len(data),
            "raw_path": str(raw_path.relative_to(root)),
            "source_path": str(source.relative_to(root)),
            "imported_at_utc": _now(),
            "agent_type": agent_type,
            "validation_status": validation.status,
            "validation_errors": validation.errors,
            "prompt_sha256": request["prompt_sha256"],
        }
        rows.append(row)
        existing[request_id] = row
        imported += 1
        if validation.valid and validation.parsed is not None:
            (valid_dir / f"{request_id}.json").write_text(
                json.dumps(validation.parsed, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        else:
            invalid += 1

    rows.sort(key=lambda row: row["request_id"])
    jsonl_write(index_path, rows)
    summary = {
        "expected": len(manifest),
        "imported_now": imported,
        "already_imported": skipped,
        "missing": missing,
        "invalid_now": invalid,
        "total_imported": len(rows),
    }
    (root / "results" / "processed" / "import_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return summary
