"""Is the translation complete? python -X utf8 tools/check_phase6.py (exit 1 with the reasons if not)

- every string has checked English (`batches.py lint`) that fits its box (`fit.py`);
- every chapter of the story pass has a current ok/fixed verdict (work/qa/story, on this machine only);
- every texture of the graphics survey is redrawn or kept with a reason (`gfx.py check`);
- every movie with Japanese in the picture has its text in English in movies/ (the re-encode is phase 7)."""
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORY = "work/qa/story"
CHAINS = {
    "text": [["tools/batches.py", "lint"], ["tools/fit.py"]],
    "story pass": [["tools/batches.py", "chapters"],
                   ["tools/skill.py", "qa_gate.py", "init", f"{STORY}/manifest.tsv", f"{STORY}/chapters", "--glob", "*.txt"],
                   ["tools/skill.py", "qa_gate.py", "check", f"{STORY}/manifest.tsv", f"{STORY}/verdicts"]],
    "graphics": [["tools/gfx.py", "check"]],
}
MOVIES = {"0002": 5, "0003": 5, "0004": 3}     # movies/<name>.tsv: columns; 0005 shows the roll of 0004
JAPANESE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff\uff01-\uff9f]")


def chain(steps):
    said = ""
    for step in steps:
        # DEVNULL: under a harness our own stdin can be an invalid handle, which a child cannot inherit
        run = subprocess.run([sys.executable, "-X", "utf8", *step], cwd=ROOT, stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, encoding="utf-8")
        said += run.stdout + run.stderr
        if run.returncode:
            return False, said
    return True, said


def movies():
    bad = []
    for name, columns in MOVIES.items():
        for n, line in enumerate((ROOT / "movies" / f"{name}.tsv").read_text(encoding="utf-8").splitlines(), 1):
            if line.startswith("#"):
                continue
            cells = line.split("\t")
            if len(cells) != columns or not cells[-1].strip() or JAPANESE.search(cells[-1]):
                bad.append(f"movies/{name}.tsv:{n}: {line}")
    return not bad, "\n".join(bad)


if __name__ == "__main__":
    with ThreadPoolExecutor(len(CHAINS)) as pool:
        results = dict(zip(CHAINS, pool.map(chain, CHAINS.values())))
    results["movies"] = movies()
    for name, (good, said) in results.items():
        print(f"{name}: {'OK' if good else 'FAILED'}")
        if not good:
            print(said[-3000:])
    sys.exit(not all(good for good, _ in results.values()))
