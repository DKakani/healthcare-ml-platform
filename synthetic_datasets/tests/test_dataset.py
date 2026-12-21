"""Build the small dataset twice and run every check on it. Slow steps run side by side."""

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def start(folder: Path, module: str, *args: str, measured: bool = True) -> subprocess.Popen:
    """measured=False skips coverage, which makes repeated work much slower. Use it for code another run already measures."""
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONUTF8": "1"}
    if not measured:
        env = {name: value for name, value in env.items() if not name.startswith("COVERAGE_")}
    command = [sys.executable, "-m", f"generator.{module}", *args]
    return subprocess.Popen(command, cwd=folder, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def finish(process: subprocess.Popen) -> str:
    output, _ = process.communicate(timeout=300)
    assert process.returncode == 0, output[-4000:]
    return output


@pytest.fixture(scope="session")
def folder(tmp_path_factory):
    folder = tmp_path_factory.mktemp("dataset")
    first = start(folder, "generate", "--out", "data/small", "--workers", "3")
    second = start(folder, "generate", "--out", "data/again", "--workers", "2", measured=False)
    finish(first)
    finish(second)
    return folder


@pytest.fixture(scope="session")
def checks(folder):
    """validate: schema, keys, rules, realism. check_landing: files rebuild the clean tables. test_checks: broken data is noticed."""
    return {
        name: start(folder, name, measured=name != "test_checks")
        for name in ("validate", "check_landing", "test_checks")
    }


@pytest.mark.parametrize("name", ["validate", "check_landing", "test_checks"])
def test_check_passes(checks, name):
    assert "PASSED" in finish(checks[name])


def fingerprint(folder: Path) -> dict[str, str]:
    """Hash of every data file. The two reports beside them hold a time, so they are left out."""
    files = [p for part in ("clean", "landing", "answer_key") for p in (folder / part).rglob("*") if p.is_file()]
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def test_running_twice_gives_the_same_files(folder):
    first = fingerprint(folder / "data/small")
    assert len(first) > 1000
    assert first == fingerprint(folder / "data/again")


def test_generated_docs_match_the_schema(folder, tmp_path):
    """Rebuild the dictionary, table scripts and ERD in a copy. A difference means someone forgot to rebuild them."""
    for name in ("generator", "seeds"):
        shutil.copytree(ROOT / name, tmp_path / name, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(ROOT / "scales.json", tmp_path)
    (tmp_path / "data/small").mkdir(parents=True)
    shutil.copy(folder / "data/small/manifest.json", tmp_path / "data/small")
    env = {**os.environ, "PYTHONPATH": str(tmp_path), "PYTHONUTF8": "1"}
    for module in ("build_docs", "build_erd"):
        subprocess.run([sys.executable, "-m", f"generator.{module}"], cwd=tmp_path, env=env, check=True)
    built = [tmp_path / "DATA_DICTIONARY.md", tmp_path / "ERD.md", *sorted((tmp_path / "redshift").iterdir())]
    assert len(built) == 10
    for path in built:
        committed = ROOT / path.relative_to(tmp_path)
        assert path.read_text(encoding="utf-8") == committed.read_text(encoding="utf-8"), f"rebuild {committed.name}"
