"""Save the tab-separated rows of a subagent's final report (from its JSONL transcript) into a TSV.
usage: python -X utf8 tools/recon/agent_report.py TRANSCRIPT.output OUT.tsv"""
import json
import sys

last = ""
for line in open(sys.argv[1], encoding="utf-8"):
    m = json.loads(line).get("message", {})
    if m.get("role") != "assistant" or not isinstance(m.get("content"), list):
        continue
    for part in m["content"]:
        rows = [r for r in part.get("text", "").splitlines() if r.count("\t") >= 3] if part.get("type") == "text" else []
        if rows:
            last = "\n".join(rows) + "\n"
open(sys.argv[2], "w", encoding="utf-8", newline="\n").write(last)
print(last.count("\n"), "rows")
