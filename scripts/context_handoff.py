#!/usr/bin/env python3
"""Create and validate a compact context handoff Markdown file.

The script intentionally operates on explicit inputs. Codex hosts do not expose a
portable API for reading the live conversation or deleting its history.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path


HEADINGS = (
    "## Goal",
    "## Acceptance criteria",
    "## Current state",
    "## Decisions and constraints",
    "## Files and commands",
    "## Open items",
    "## Next action",
)


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def section(title: str, value: str) -> str:
    value = value.strip() or "None recorded."
    return f"{title}\n{value}\n"


def render(args: argparse.Namespace) -> str:
    criteria = "\n".join(f"- {item}" for item in args.acceptance) or "- None recorded."
    decisions = "\n".join(f"- {item}" for item in args.decision) or "- None recorded."
    files = "\n".join(f"- {item}" for item in args.file_item) or "- None recorded."
    open_items = "\n".join(f"- {item}" for item in args.open_item) or "- None recorded."
    parts = [
        "# Context Handoff\n",
        f"Updated: {args.updated or now_iso()}\n",
        section("## Goal", args.goal),
        section("## Acceptance criteria", criteria),
        section("## Current state", args.state),
        section("## Decisions and constraints", decisions),
        section("## Files and commands", files),
        section("## Open items", open_items),
        section("## Next action", args.next_action),
    ]
    return "\n".join(parts).rstrip() + "\n"


def write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def validate(path: Path) -> list[str]:
    if not path.is_file():
        return [f"missing file: {path}"]
    text = path.read_text(encoding="utf-8")
    errors = [f"missing heading: {heading}" for heading in HEADINGS if heading not in text]
    if "## Next action\nNone recorded." in text or "## Next action\n- None recorded." in text:
        errors.append("next action is empty")
    if len(text.split()) > 1800:
        errors.append("handoff exceeds 1,800 words")
    return errors


def parse_samples(raw: str) -> list[int]:
    try:
        samples = [int(item.strip()) for item in raw.split(",") if item.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("samples must be comma-separated integers") from exc
    if any(sample < 0 for sample in samples):
        raise argparse.ArgumentTypeError("samples cannot be negative")
    if len(samples) < 2:
        raise argparse.ArgumentTypeError("at least two samples are required")
    return samples


def trend_decision(
    samples: list[int],
    growth_ratio: float,
    max_tokens: int | None,
    usage_threshold: float,
) -> tuple[bool, str, list[float]]:
    ratios = [current / previous for previous, current in zip(samples, samples[1:]) if previous]
    latest = samples[-1]
    if max_tokens and latest >= max_tokens * usage_threshold:
        return True, f"usage reached {latest}/{max_tokens} tokens", ratios
    if len(ratios) >= 2 and ratios[-1] >= growth_ratio and ratios[-2] >= growth_ratio:
        return True, f"two consecutive growth ratios reached {growth_ratio:.2f}x", ratios
    return False, "no checkpoint threshold reached", ratios


def record_pressure(path: Path, tokens: int, limit: int | None, growth_ratio: float, usage_threshold: float) -> int:
    state = {"samples": []}
    if path.is_file():
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            state = {"samples": []}
    samples = [int(value) for value in state.get("samples", []) if int(value) >= 0]
    samples.append(tokens)
    samples = samples[-12:]
    checkpoint, reason, ratios = trend_decision(samples, growth_ratio, limit, usage_threshold)
    payload = {"samples": samples, "checkpoint": checkpoint, "reason": reason}
    write_atomic(path, json.dumps(payload, ensure_ascii=True, indent=2) + "\n")
    print(json.dumps({**payload, "ratios": [round(ratio, 3) for ratio in ratios]}, ensure_ascii=True))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    write = subparsers.add_parser("write", help="write a handoff atomically")
    write.add_argument("--output", required=True, type=Path)
    write.add_argument("--goal", required=True)
    write.add_argument("--state", required=True)
    write.add_argument("--next-action", required=True)
    write.add_argument("--updated")
    write.add_argument("--acceptance", action="append", default=[])
    write.add_argument("--decision", action="append", default=[])
    write.add_argument("--file-item", action="append", default=[])
    write.add_argument("--open-item", action="append", default=[])
    check = subparsers.add_parser("check", help="validate an existing handoff")
    check.add_argument("path", type=Path)
    trend = subparsers.add_parser("trend", help="decide whether token growth warrants a checkpoint")
    trend.add_argument("--samples", required=True, type=parse_samples)
    trend.add_argument("--growth-ratio", type=float, default=1.5)
    trend.add_argument("--max-tokens", type=int)
    trend.add_argument("--usage-threshold", type=float, default=0.75)
    record = subparsers.add_parser("record", help="append a token sample and evaluate pressure")
    record.add_argument("--state", required=True, type=Path)
    record.add_argument("--tokens", required=True, type=int)
    record.add_argument("--max-tokens", type=int)
    record.add_argument("--growth-ratio", type=float, default=1.5)
    record.add_argument("--usage-threshold", type=float, default=0.75)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.command == "write":
        content = render(args)
        write_atomic(args.output, content)
        errors = validate(args.output)
        if errors:
            for error in errors:
                print(f"ERROR: {error}")
            return 1
        print(f"Wrote {args.output} ({len(content.split())} words)")
        return 0
    if args.command == "check":
        errors = validate(args.path)
        if errors:
            for error in errors:
                print(f"ERROR: {error}")
            return 1
        print(f"OK: {args.path}")
        return 0
    if args.command == "trend":
        checkpoint, reason, ratios = trend_decision(
            args.samples, args.growth_ratio, args.max_tokens, args.usage_threshold
        )
        print(json.dumps({"checkpoint": checkpoint, "reason": reason, "ratios": [round(ratio, 3) for ratio in ratios]}))
        return 0
    if args.tokens < 0:
        print("ERROR: tokens cannot be negative")
        return 1
    return record_pressure(args.state, args.tokens, args.max_tokens, args.growth_ratio, args.usage_threshold)


if __name__ == "__main__":
    raise SystemExit(main())

