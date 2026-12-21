import json

import check_pr
import pytest
import repo_guard

GOOD = """## What changed
Added a check.
## Why
To catch mistakes.
## How it was tested
pytest
## Risk and rollback
None; revert the commit.
## Self-review
- [x] I read the full diff
"""


def test_good_pull_request_passes():
    assert check_pr.problems("feat: add a file check", GOOD) == []
    assert check_pr.problems("fix(evv)!: drop repeated events", GOOD.replace("\n", "\r\n")) == []


@pytest.mark.parametrize("title", ["update stuff", "feat add a check", "feat: x", ""])
def test_bad_title_fails(title):
    assert check_pr.problems(title, GOOD)


def test_empty_section_and_unticked_box_fail():
    assert check_pr.problems("feat: add a file check", GOOD.replace("pytest", "<!-- how? -->"))
    assert check_pr.problems("feat: add a file check", GOOD.replace("[x]", "[ ]"))
    assert check_pr.problems("feat: add a file check", "")


def test_dependabot_needs_only_a_title():
    assert check_pr.problems("chore: bump pandas", "", bot=True) == []


@pytest.mark.parametrize(("body", "code"), [(GOOD, 0), (None, 1)])
def test_main_reads_the_event(tmp_path, monkeypatch, body, code):
    pr = {"title": "feat: add a file check", "body": body, "user": {"login": "me"}, "additions": 500, "deletions": 0}
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": pr}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    with pytest.raises(SystemExit) as stop:
        check_pr.main()
    assert stop.value.code == code


def test_guard_finds_each_problem(tmp_path):
    real_looking = "-".join(("123", "45", "6789"))  # split so the guard does not flag this file
    texts = {
        "patients.csv": "a,b",
        "notes.md": f"SSN {real_looking}\n[gone](missing.md)",
        "big.txt": "x" * (repo_guard.MAX_BYTES + 1),
    }
    for name, text in texts.items():
        (tmp_path / name).write_text(text)
    found = "\n".join(repo_guard.problems(tmp_path, [tmp_path / name for name in texts]))
    for expected in ("patients.csv: data", "notes.md:1: looks like", "broken link to missing.md", "big.txt: larger"):
        assert expected in found


def test_guard_allows_synthetic_ssns_and_good_links(tmp_path):
    page = tmp_path / "ok.md"
    page.write_text("SSN 984-73-1098, [self](ok.md#top), [web](https://example.com)")
    assert repo_guard.problems(tmp_path, [page]) == []


def test_this_repo_is_clean():
    with pytest.raises(SystemExit) as stop:
        repo_guard.main()
    assert not stop.value.code
