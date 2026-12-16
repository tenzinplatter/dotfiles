#!/usr/bin/env python3
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, TypedDict

TOTAL_BUDGET = 9500
MESSAGE_CAP = 1500
TRUNCATION_MARKER = " […truncated…]"

TEMPLATE = """Structure the compaction summary with exactly these sections:

1. Goal: the user's original goal plus later redirections. Later redirections win.
2. Decisions & constraints: what the user decided or asked for, and preferences they stated during the session.
3. Findings: established facts and conclusions with file:line refs. Conclusions only, not how they were reached.
4. Ruled out: one line per dead end, formatted "X - because Y". This is the only trace of investigation to keep.
5. State: files changed, what is done, what is verified versus assumed.
6. Next steps / open questions.

Drop: investigation narrative, tool output, file contents, superseded hypotheses."""

MESSAGES_HEADER = "User's messages, verbatim (authoritative source for the Goal section):"
FOCUS_HEADER = "User's focus for this compaction:"

SYSTEM_REMINDER = re.compile(r"<system-reminder[^>]*>.*?</system-reminder[^>]*>", re.DOTALL)
COMMAND_NAME = re.compile(r"<command-name>(.*?)</command-name>", re.DOTALL)
COMMAND_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.DOTALL)

Trigger = Literal["manual", "auto"]


class HookInput(TypedDict, total=False):
    transcript_path: str
    trigger: Trigger
    custom_instructions: str | None


@dataclass(frozen=True)
class Omitted:
    count: int

    def render(self) -> str:
        return f"[… {self.count} earlier messages omitted …]"


def read_hook_input() -> HookInput:
    return json.load(sys.stdin)


def read_entries(path: Path) -> list[dict]:
    entries: list[dict] = []
    for line in path.read_text(errors="replace").splitlines():
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return entries


def is_human_entry(entry: dict) -> bool:
    origin = entry.get("origin") or {}
    return (
        entry.get("type") == "user"
        and origin.get("kind") == "human"
        and not entry.get("isMeta")
        and not entry.get("isSidechain")
        and not entry.get("isCompactSummary")
    )


def content_text(entry: dict) -> str:
    content = entry["message"]["content"]
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content if b.get("type") == "text")


def expand_command(text: str) -> str:
    name = COMMAND_NAME.search(text)
    if not name:
        return text
    args = COMMAND_ARGS.search(text)
    return f"{name.group(1).strip()} {args.group(1).strip() if args else ''}".strip()


def clean_message(text: str) -> str:
    return expand_command(SYSTEM_REMINDER.sub("", text)).strip()


def human_messages(entries: list[dict]) -> list[str]:
    cleaned = (clean_message(content_text(e)) for e in entries if is_human_entry(e))
    return [m for m in cleaned if m]


def truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - len(TRUNCATION_MARKER)] + TRUNCATION_MARKER


def render_messages(messages: list[str]) -> list[str]:
    return [f"- {truncate(m, MESSAGE_CAP)}" for m in messages]


def select_within_budget(rendered: list[str], budget: int) -> list[str]:
    if not rendered:
        return []
    first, rest = rendered[0], rendered[1:]
    marker_cost = len(Omitted(len(rest)).render()) + 1
    remaining = budget - len(first) - 1 - marker_cost
    kept: list[str] = []
    for item in reversed(rest):
        if len(item) + 1 > remaining:
            break
        kept.append(item)
        remaining -= len(item) + 1
    kept.reverse()
    omitted = len(rest) - len(kept)
    if omitted == 0:
        return [first, *kept]
    return [first, Omitted(omitted).render(), *kept]


def focus_block(custom_instructions: str | None) -> str:
    if not custom_instructions:
        return ""
    return f"\n\n{FOCUS_HEADER}\n{truncate(custom_instructions, 1500)}"


def messages_block(messages: list[str], budget: int) -> str:
    if not messages:
        return ""
    lines = select_within_budget(render_messages(messages), budget)
    return f"\n\n{MESSAGES_HEADER}\n" + "\n".join(lines)


def load_messages(transcript_path: str | None) -> list[str]:
    if not transcript_path:
        return []
    return human_messages(read_entries(Path(transcript_path)))


def build_output(hook_input: HookInput) -> str:
    focus = focus_block(hook_input.get("custom_instructions"))
    header_cost = len(TEMPLATE) + len(focus) + len(MESSAGES_HEADER) + 4
    messages = load_messages(hook_input.get("transcript_path"))
    return TEMPLATE + focus + messages_block(messages, TOTAL_BUDGET - header_cost)


def safe_output() -> str:
    try:
        return build_output(read_hook_input())
    except Exception:
        return TEMPLATE


def main() -> None:
    print(safe_output())
    sys.exit(0)


if __name__ == "__main__":
    main()
