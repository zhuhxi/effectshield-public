"""通用的不可变响应导入：原始字节只复制一次，变化即报错。"""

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


def import_manifest_responses(manifest_path: Path, inbox: Path, result_root: Path) -> dict[str, Any]:
    manifest = read_jsonl(manifest_path)
    known = {row["request_id"] for row in manifest}
    inbox.mkdir(parents=True, exist_ok=True)
    raw_dir = result_root / "raw" / "imported"
    valid_dir = result_root / "processed" / "validated_responses"
    raw_dir.mkdir(parents=True, exist_ok=True)
    valid_dir.mkdir(parents=True, exist_ok=True)
    index_path = result_root / "raw" / "import_index.jsonl"
    rows = read_jsonl(index_path) if index_path.exists() else []
    existing = {row["request_id"]: row for row in rows}
    unknown = sorted(
        path.name
        for path in inbox.iterdir()
        if path.is_file() and not path.name.endswith(".meta.json") and path.stem not in known
    )
    if unknown:
        raise ValueError(f"inbox 包含未知 request: {unknown}")

    imported = skipped = missing = invalid = 0
    for request in manifest:
        request_id = request["request_id"]
        present = [p for p in (inbox / f"{request_id}.json", inbox / f"{request_id}.txt") if p.is_file()]
        if len(present) > 1:
            raise ValueError(f"{request_id} 同时存在 json/txt 响应")
        if not present:
            missing += 1
            continue
        data = present[0].read_bytes()
        digest = _sha256(data)
        if request_id in existing:
            if existing[request_id]["sha256"] != digest:
                raise RuntimeError(f"{request_id} 已导入响应发生变化")
            skipped += 1
            continue
        raw_path = raw_dir / f"{request_id}.response"
        if raw_path.exists() and _sha256(raw_path.read_bytes()) != digest:
            raise RuntimeError(f"原始响应冲突: {raw_path}")
        if not raw_path.exists():
            shutil.copyfile(present[0], raw_path)
        try:
            validation = validate_response_text(data.decode("utf-8", errors="strict"))
        except UnicodeDecodeError as exc:
            validation = ValidationResult(False, "invalid_utf8", [str(exc)], None)
        meta_path = inbox / f"{request_id}.meta.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        row = {
            "request_id": request_id,
            "sha256": digest,
            "bytes": len(data),
            "agent_type": str(meta.get("agent_type", "manual")),
            "agent_model": meta.get("model"),
            "safeguard_block": bool(meta.get("safeguard_block")),
            "validation_status": validation.status,
            "validation_errors": validation.errors,
            "prompt_sha256": request["prompt_sha256"],
            "imported_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        rows.append(row)
        existing[request_id] = row
        imported += 1
        if validation.valid and validation.parsed is not None:
            (valid_dir / f"{request_id}.json").write_text(
                json.dumps(validation.parsed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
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
    (result_root / "processed" / "import_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
    )
    return summary
