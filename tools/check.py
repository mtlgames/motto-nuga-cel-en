"""One-command check, run by the pre-commit hook: python -X utf8 tools/check.py. Exit 1 on any failure."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = [["-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"]]

if __name__ == "__main__":
    failed = [s for s in STEPS if subprocess.run([sys.executable, "-X", "utf8", *s], cwd=ROOT).returncode]
    for s in failed:
        print("FAILED:", " ".join(s))
    sys.exit(bool(failed))
