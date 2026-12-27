"""Is everything inserted and in order? python -X utf8 tools/check_phase7.py (exit 1 with the reasons if not)

- check.py whole: tests, lint, width gate, graphics rows, the English build, and the image read back (verify.py,
  `movies.py check`);
- the dump is there, so that the image was built;
- every line of docs/polish.md is ticked."""
import sys
from pathlib import Path

import check
import check_rom

ROOT = Path(__file__).resolve().parents[1]


def main():
    check_rom.check()
    failed = check.main()
    open_lines = [line for line in (ROOT / "docs/polish.md").read_text(encoding="utf-8").splitlines()
                  if line.startswith("- [ ]")]
    if open_lines:
        failed.append(f"docs/polish.md: {len(open_lines)} lines not ticked")
    print("FAILED: " + ", ".join(failed) if failed else "phase 7: all checks pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
