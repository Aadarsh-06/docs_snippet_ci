"""Every corrected sample must meet the same accept/reject contract."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from snippetci.contract import cases, run_cli

FIXED = Path(__file__).parents[1] / "fixed"
COMMANDS = {
    "python": [sys.executable, "cli.py"],
    "node": ["node", "cli.js"],
    "php": ["php", "cli.php"],
    "go": ["./verify"],
    "java": ["java", "-cp", ".", "VerifyWebhook"],
}
BUILD = {"go": ["go", "build", "-o", "verify", "main.go"], "java": ["javac", "VerifyWebhook.java"]}


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    done = {}

    def build(lang):
        if lang not in done:
            tool = {"python": sys.executable, "java": "javac"}.get(lang, lang)
            # macOS ships a javac stub that exists but does nothing, so ask for a version.
            probe = [tool, "version" if lang == "go" else "--version"]
            missing = not shutil.which(tool) or subprocess.run(probe, capture_output=True).returncode
            if missing:
                if os.environ.get("REQUIRE_ALL_LANGUAGES"):
                    pytest.fail(f"{lang} toolchain is required but missing")
                pytest.skip(f"{lang} toolchain not installed")
            out = tmp_path_factory.mktemp(lang)
            shutil.copytree(FIXED / lang, out, dirs_exist_ok=True)
            if lang in BUILD:
                subprocess.run(BUILD[lang], cwd=out, check=True, timeout=120)
            done[lang] = out
        return done[lang]
    return build


@pytest.mark.parametrize("case", cases(), ids=lambda c: c["name"])
@pytest.mark.parametrize("lang", COMMANDS)
def test_contract(built, lang, case):
    assert run_cli(COMMANDS[lang], case, cwd=built(lang)) is case["accept"]
