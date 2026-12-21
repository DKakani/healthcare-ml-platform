"""Stop files that must never reach this public repo.  python tools/repo_guard.py

Looks only at files Git tracks: data files, large files, SSNs that could be real, and broken links in the docs.
"""

import re
import subprocess
import sys
from pathlib import Path

DATA = {".csv", ".tsv", ".parquet", ".jsonl", ".xlsx", ".xls", ".gz", ".zip", ".db", ".sqlite", ".env", ".pem", ".key"}
MAX_BYTES = 2_000_000
# No real SSN starts with 000, 666 or 9. The generator uses 9, so anything else could be a real person's.
SSN = re.compile(r"(?<![\d-])(?!000|666|9)\d{3}-(?!00)\d{2}-(?!0000)\d{4}(?![\d-])")
LINK = re.compile(r"\]\(([^)\s]+)\)")


def tracked(root: Path) -> list[Path]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout
    return [root / name for name in out.decode().split("\0") if name]


def problems(root: Path, files: list[Path]) -> list[str]:
    found = []
    for path in files:
        if not path.is_file():  # deleted but not yet committed
            continue
        name = path.relative_to(root).as_posix()
        if path.suffix.lower() in DATA or path.name == ".env":
            found.append(f"{name}: data and credential files do not belong in the repo")
        if path.stat().st_size > MAX_BYTES:
            found.append(f"{name}: larger than {MAX_BYTES // 1_000_000} MB")
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:  # an image
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if SSN.search(line):
                found.append(f"{name}:{number}: looks like a real SSN")
        if path.suffix == ".md":
            for link in LINK.findall(text):
                target = link.split("#")[0]
                if target and "://" not in link and not link.startswith("mailto:"):
                    if not (path.parent / target).exists():
                        found.append(f"{name}: broken link to {target}")
    return found


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    files = tracked(root)
    found = problems(root, files)
    print("\n".join(found) or f"{len(files)} files checked, no problems")
    sys.exit(bool(found))


if __name__ == "__main__":
    main()
