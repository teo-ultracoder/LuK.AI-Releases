"""Validate LuK.AI supervised fine-tuning conversations stored as JSONL."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED_ROLES = {"system", "user", "assistant"}


def validate_messages(value: Any, location: str) -> str:
    if not isinstance(value, dict) or not isinstance(value.get("messages"), list):
        raise ValueError(f"{location}: expected an object with a 'messages' array")

    messages = value["messages"]
    if len(messages) < 2:
        raise ValueError(f"{location}: a conversation needs at least two turns")

    expected_role = "user"
    for index, message in enumerate(messages):
        if not isinstance(message, dict):
            raise ValueError(f"{location}: message {index + 1} must be an object")
        role = message.get("role")
        content = message.get("content")
        if role not in ALLOWED_ROLES:
            raise ValueError(f"{location}: message {index + 1} has unsupported role {role!r}")
        if not isinstance(content, str) or not content.strip():
            raise ValueError(f"{location}: message {index + 1} has empty or non-text content")
        if role == "system":
            if index != 0 or expected_role != "user":
                raise ValueError(f"{location}: a system message is only allowed first")
            continue
        if role != expected_role:
            raise ValueError(f"{location}: expected {expected_role!r} role at message {index + 1}")
        expected_role = "assistant" if role == "user" else "user"

    if messages[-1].get("role") != "assistant":
        raise ValueError(f"{location}: each conversation must end with an assistant answer")

    canonical = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_file(path: Path) -> set[str]:
    if not path.is_file():
        raise ValueError(f"Dataset file not found: {path}")

    fingerprints: set[str] = set()
    count = 0
    with path.open("r", encoding="utf-8-sig") as dataset_file:
        for line_number, raw_line in enumerate(dataset_file, start=1):
            if not raw_line.strip():
                continue
            try:
                example = json.loads(raw_line)
            except json.JSONDecodeError as error:
                raise ValueError(f"{path}:{line_number}: invalid JSON: {error.msg}") from error
            fingerprint = validate_messages(example, f"{path}:{line_number}")
            if fingerprint in fingerprints:
                raise ValueError(f"{path}:{line_number}: duplicate conversation in this file")
            fingerprints.add(fingerprint)
            count += 1

    if count == 0:
        raise ValueError(f"Dataset file is empty: {path}")
    if count < 100:
        print(f"Warning: {path} has {count} examples; fine-tuning quality will be limited.")
    else:
        print(f"Validated {count} conversations: {path}")
    return fingerprints


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--eval", type=Path, required=True)
    args = parser.parse_args()

    try:
        train_hashes = validate_file(args.train)
        eval_hashes = validate_file(args.eval)
        overlap = train_hashes.intersection(eval_hashes)
        if overlap:
            raise ValueError(f"Train/eval leakage: {len(overlap)} identical conversation(s) appear in both files")
    except (OSError, ValueError) as error:
        print(f"Dataset validation failed: {error}", file=sys.stderr)
        return 1

    print(f"Dataset is structurally valid: {len(train_hashes)} train, {len(eval_hashes)} eval conversations.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
