"""Is the translation complete? python -X utf8 tools/check_phase6.py (exit 1 with the reasons if not)

- every string has checked English (`batches.py lint`) that fits its box (`fit.py`);
- every batch's output passes `batches.py check`, and every line of every batch was in a line review (work/tl, work/review);
- every chapter of the story pass was reviewed as it reads now, with nothing Critical or Important (work/qa/story);
- every texture of the graphics survey is redrawn or kept with a reason (`gfx.py check`), and no box leaves a stroke
  nobody looked at (`gfx.py edges`);
- every movie with Japanese in the picture has its text in English in movies/ (the re-encode is phase 7).
The batches, reviews and verdicts are on this machine only."""
import hashlib
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORY = "work/qa/story"
BATCHES = sorted(p for p in (ROOT / "work/tl").glob("b*.tsv") if re.fullmatch(r"b\d+", p.stem))
CHAINS = {
    "text": [["tools/batches.py", "lint"], ["tools/fit.py"]],
    "batches": [["tools/batches.py", "check", *(p.stem for p in BATCHES)]],
    "story pass": [["tools/batches.py", "chapters"],
                   ["tools/skill.py", "qa_gate.py", "init", f"{STORY}/manifest.tsv", f"{STORY}/chapters", "--glob", "*.txt"],
                   ["tools/skill.py", "qa_gate.py", "check", f"{STORY}/manifest.tsv", f"{STORY}/verdicts"]],
    "graphics": [["tools/gfx.py", "check"], ["tools/gfx.py", "edges"]],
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


def ids(path):
    return {line.split("\t")[0] for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}


def line_reviews():
    """Lines of a batch that no pairs file with a report covers."""
    pairs = [p for p in (ROOT / "work/review").glob("*.txt.hashes") if Path(str(p)[:-len(".txt.hashes")] + ".md").exists()]
    seen = set().union(*map(ids, pairs))
    bad = [f"{p.stem}: {len(left)} lines in no line review: {sorted(left)[:5]}" for p in BATCHES if (left := ids(p) - seen)]
    return bool(BATCHES) and not bad, "\n".join(bad) or "no batches in work/tl"


def story_reviews():
    """Chapters whose report judged other text than today's (review.py keeps the hash), or found something."""
    bad = []
    for path in sorted((ROOT / STORY / "chapters").glob("*.txt")):
        report, judged = (ROOT / STORY / "reports" / f"{path.stem}{ext}" for ext in (".md", ".sha1"))
        now = hashlib.sha1(path.read_bytes()).hexdigest()
        if not report.exists() or not judged.exists() or judged.read_text(encoding="utf-8").strip() != now:
            bad.append(f"{path.stem}: changed since its story review")
            continue
        text = report.read_text(encoding="utf-8")
        for name in ("Critical", "Important"):
            found = re.search(rf"^#### {name}\b.*\n([\s\S]*?)(?=^###)", text, re.M)
            if not found or not re.fullmatch(r"\W*none\W*", found[1], re.I):
                bad.append(f"{path.stem}: {name} findings in its story review")
    return not bad, "\n".join(bad)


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
    results |= {"line reviews": line_reviews(), "story reviews": story_reviews(), "movies": movies()}
    for name, (good, said) in results.items():
        print(f"{name}: {'OK' if good else 'FAILED'}")
        if not good:
            print(said[-3000:])
    sys.exit(not all(good for good, _ in results.values()))
