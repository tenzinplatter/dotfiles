import json
import re
import shlex
import subprocess
import sys

ORG = "greenroom-robotics/"
TAG = re.compile(r"\[sc-(\d+|none)\]")
TITLE_FLAGS = ("--title", "-t")


def git(cwd: str, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    return result.stdout.strip()


def pr_title(command: str) -> str:
    try:
        tokens = shlex.split(command)
    except ValueError:
        return ""
    for i, token in enumerate(tokens):
        if token in TITLE_FLAGS and i + 1 < len(tokens):
            return tokens[i + 1]
        if token.startswith("--title="):
            return token.removeprefix("--title=")
    return ""


def story_hint(cwd: str) -> str:
    branch = git(cwd, "branch", "--show-current")
    if match := re.search(r"sc-(\d+)", branch):
        return f"Branch '{branch}' names story sc-{match.group(1)}: put [sc-{match.group(1)}] in the title and retry."
    return (
        "Find the story: use the Shortcut MCP to list stories in the active Platform team iteration(s) "
        "and match against this branch and its changes. If none clearly match, ask the user with "
        "AskUserQuestion for the story id. Then put [sc-<id>] in the title and retry. "
        "If the user says there is no story, use [sc-none]."
    )


def main() -> None:
    event = json.load(sys.stdin)
    command: str = event.get("tool_input", {}).get("command", "")
    cwd: str = event.get("cwd", ".")
    if not re.search(r"\bgh\s+pr\s+create\b", command):
        return
    if ORG not in command and ORG not in git(cwd, "remote", "get-url", "origin"):
        return
    if TAG.search(pr_title(command)):
        return

    print(
        "greenroom-robotics PRs must name their Shortcut story in an explicit --title, after the "
        "conventional prefix, e.g. 'fix(ci): [sc-123] ...'. Shortcut only links a PR from its title; "
        "a bare [sc-123] in the body is just a mention (use [link sc-123] there for other stories). "
        f"{story_hint(cwd)}",
        file=sys.stderr,
    )
    sys.exit(2)


if __name__ == "__main__":
    main()
