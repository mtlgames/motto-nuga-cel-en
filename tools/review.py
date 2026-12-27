"""Independent reviews by the review agent (docs/decisions.md D7), several at once.

    python -X utf8 tools/review.py batch NAME b001,b002 [NAME b003,b004 ...]   per-batch review of merged batches:
                                              work/review/NAME.txt (pairs) -> work/review/NAME.md (report)
    python -X utf8 tools/review.py pairs NAME...   the same for pairs files that are there already (`batches.py rest`)
    python -X utf8 tools/review.py story FILE...   story pass of chapter files -> work/qa/story/reports/<chapter>.md,
                                              the reviewed text's hash in <chapter>.sha1, and the verdict. Run
                                              `batches.py chapters` first; never write a verdict by hand

The whole brief, glossary, voices, synopsis, the notes for the events and the text go into the prompt: the reviewer runs
nothing. --agent SPEC overrides codex; --jobs N (default 4)."""
import hashlib
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVIEW, REPORTS, VERDICTS = ROOT / "work/review", ROOT / "work/qa/story/reports", ROOT / "work/qa/story/verdicts"
NOTES = (("A", 1, 24), ("B", 25, 75), ("C", 75, 205), ("D", 205, 239))


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def prompt(brief, text):
    events = {int(n) for n in re.findall(r"^>> ev(\d+):", text, re.M)}
    notes = [f"docs/notes/{name}.md" for name, lo, hi in NOTES if any(lo <= e <= hi for e in events)]
    parts = [read(brief), "Everything you need is below; the paths in the brief name these sections. You need no tools."]
    for path in ("glossary.md", "docs/style-reference.md", "docs/synopsis.md", *notes):
        parts.append(f"===== {path} =====\n{read(path)}")
    parts.append(f"===== TEXT TO REVIEW =====\n{text}")
    return "\n\n".join(parts)


def run(job):
    brief, source, out, agent = job
    out.parent.mkdir(parents=True, exist_ok=True)
    text = source.read_text(encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "tools/skill.py"), "review_agent.py", agent, "--out", str(out)],
                          input=prompt(brief, text), text=True, encoding="utf-8", capture_output=True, cwd=ROOT)
    ok = done.returncode == 0 and out.exists()
    if ok and out.parent == REPORTS:    # which text the report judged, for check_phase6.py; and its verdict
        out.with_suffix(".sha1").write_text(hashlib.sha1(text.encode("utf-8")).hexdigest() + "\n", encoding="utf-8")
        gate = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools/skill.py"), "qa_gate.py", "verdict",
                               str(out), str(VERDICTS / f"{out.stem}.tsv")], cwd=ROOT, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, encoding="utf-8")
        ok, done = gate.returncode == 0, gate
    verdict = out.read_text(encoding="utf-8").split("### Assessment")[-1].strip()[:200] if ok else done.stderr[-400:]
    return f"{'done' if ok else 'FAILED'} {out.relative_to(ROOT).as_posix()}: {verdict}", ok


def main(argv):
    agent, jobs = "codex", 4
    for flag in ("--agent", "--jobs"):
        if flag in argv:
            at = argv.index(flag)
            value = argv[at + 1]
            del argv[at:at + 2]
            agent, jobs = (value, jobs) if flag == "--agent" else (agent, int(value))
    kind, args, todo = argv[0] if argv else "", argv[1:], []
    if kind == "batch" and args and len(args) % 2 == 0:
        for name, batches in zip(args[::2], args[1::2]):
            source = REVIEW / f"{name}.txt"
            subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools/batches.py"), "pairs", *batches.split(","),
                            "--out", str(source)], check=True, cwd=ROOT)
            todo.append(("docs/reviewer-brief.md", source, REVIEW / f"{name}.md", agent))
    elif kind == "pairs" and args:
        todo = [("docs/reviewer-brief.md", REVIEW / f"{name}.txt", REVIEW / f"{name}.md", agent) for name in args]
    elif kind == "story" and args:
        todo = [("docs/story-reviewer-brief.md", Path(a).resolve(), REPORTS / f"{Path(a).stem}.md", agent) for a in args]
    else:
        sys.exit(__doc__)
    with ThreadPoolExecutor(jobs) as pool:
        results = list(pool.map(run, todo))
    print("\n".join(line for line, _ in results))
    sys.exit(not all(ok for _, ok in results))


if __name__ == "__main__":
    main(sys.argv[1:])
