"""One-command check, run by the pre-commit hook: python -X utf8 tools/check.py. Exit 1 on any failure."""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = [["-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"],
         ["tools/batches.py", "lint"], ["tools/fit.py"], ["tools/gfx.py", "check"]]


def run(step):
    # DEVNULL: under a harness our own stdin can be an invalid handle, which a child cannot inherit
    return subprocess.run([sys.executable, "-X", "utf8", *step], cwd=ROOT, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                          errors="replace")


if __name__ == "__main__":
    with ThreadPoolExecutor(len(STEPS)) as pool:
        results = list(zip(STEPS, pool.map(run, STEPS)))
    for step, done in results:
        print(f"== {' '.join(step)}\n{done.stdout.strip()}")
    failed = [" ".join(step) for step, done in results if done.returncode]
    for step in failed:
        print("FAILED:", step)
    sys.exit(bool(failed))
