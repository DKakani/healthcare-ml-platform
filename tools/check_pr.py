"""Check a pull request's title and description.  Run by .github/workflows/pr.yml

The title becomes the commit message on main, because pull requests are squashed.
"""

import json
import os
import re
import sys
from pathlib import Path

TITLE = re.compile(r"^(feat|fix|docs|test|refactor|perf|chore|ci|build)(\([\w-]+\))?!?: \S.{4,}")
SECTIONS = ("What changed", "Why", "How it was tested", "Risk and rollback")
CHECKLIST = "Self-review"
LARGE = 400


def sections(body: str) -> dict[str, str]:
    body = re.sub(r"<!--.*?-->", "", body.replace("\r\n", "\n"), flags=re.S)
    parts = re.split(r"^## +(.+?) *$", body, flags=re.M)
    return {name: text.strip() for name, text in zip(parts[1::2], parts[2::2], strict=True)}


def problems(title: str, body: str, bot: bool = False) -> list[str]:
    found = []
    if not TITLE.match(title):
        found.append('Title must look like "feat: add point-in-time provider features"')
    if bot:  # Dependabot writes its own description
        return found
    got = sections(body)
    found += [f'Fill in the section "{name}"' for name in SECTIONS if not got.get(name)]
    boxes = re.findall(r"^\s*[-*] \[(.)\] (.+)$", got.get(CHECKLIST, ""), flags=re.M)
    if not boxes:
        found.append(f'Keep the "{CHECKLIST}" checklist from the template')
    found += [f"Not ticked: {text}" for mark, text in boxes if mark.lower() != "x"]
    return found


def main() -> None:
    pr = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))["pull_request"]
    found = problems(pr["title"], pr["body"] or "", pr["user"]["login"] == "dependabot[bot]")
    size = pr["additions"] + pr["deletions"]
    if size > LARGE:
        print(f"::warning::{size} changed lines. Consider splitting anything over {LARGE}.")
    for problem in found:
        print(f"::error::{problem}")
    sys.exit(bool(found))


if __name__ == "__main__":
    main()
