#!/usr/bin/env python3
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import TypedDict

LOG_DIR = Path.home() / ".claude" / "compact-logs"


class PostCompactInput(TypedDict):
    session_id: str
    compact_summary: str


def log_path(session_id: str) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return LOG_DIR / f"{session_id}-{stamp}.md"


def write_summary(hook_input: PostCompactInput) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_path(hook_input["session_id"]).write_text(hook_input["compact_summary"])


def main() -> None:
    try:
        write_summary(json.load(sys.stdin))
    except Exception:
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
