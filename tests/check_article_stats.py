#!/usr/bin/env python3
"""Stats gate: exact repo statistics quoted in articles/ must match the live repo.

Covers the two architecture articles (skills-architecture.md, agentic-system-architecture.md):
pattern counts and severity split, scanner line count, fixture row counts, design-system
size, gate control count, unit test count, corrections-log blind-spot ratio, and eval
prompt count. Exit 0 = every quoted number matches. Run via run_all.sh.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "articles"

WORD_NUM = {
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
}

failures: list[str] = []


def check(label: str, actual: int, quoted: str) -> None:
    expected = WORD_NUM.get(quoted.lower(), None)
    if expected is None and quoted.isdigit():
        expected = int(quoted)
    if expected is None:
        failures.append(f"{label}: cannot parse quoted number {quoted!r}")
    elif actual != expected:
        failures.append(f"{label}: article quotes {quoted!r}, repo has {actual}")


def main() -> int:
    skills = (ART / "skills-architecture.md").read_text(encoding="utf-8")
    agentic = (ART / "agentic-system-architecture.md").read_text(encoding="utf-8")

    patterns = json.loads((ROOT / "anti-ai" / "patterns.json").read_text(encoding="utf-8"))
    phrases = patterns["phrases"]
    sev = {"high": 0, "medium": 0, "low": 0}
    for p in phrases:
        sev[p["severity"]] += 1
    m = re.search(r"(\d+) versioned patterns; (\d+) high, (\d+) medium, (\d+) low", skills)
    if m:
        check("patterns total", len(phrases), m.group(1))
        check("patterns high", sev["high"], m.group(2))
        check("patterns medium", sev["medium"], m.group(3))
        check("patterns low", sev["low"], m.group(4))
    else:
        failures.append("skills-architecture.md: pattern-count sentence not found")

    scanner_lines = len((ROOT / "anti-ai" / "check_tells.py").read_text(encoding="utf-8").splitlines())
    m = re.search(r"check_tells\.py` \((\d+) lines\)", skills)
    if m:
        check("check_tells.py lines", scanner_lines, m.group(1))
    else:
        failures.append("skills-architecture.md: scanner line-count claim not found")

    rows = fail_n = pass_n = 0
    for fn in sorted((ROOT / "anti-ai" / "tests").glob("fixtures-*.csv")):
        with fn.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                rows += 1
                expect = (row.get("expect") or "").strip().upper()
                if expect == "FAIL":
                    fail_n += 1
                elif expect == "PASS":
                    pass_n += 1
    m = re.search(
        r"(\d+) MUST-FAIL rows all firing and (\d+) MUST-PASS rows all clean, across (\d+) CSV rows",
        skills,
    )
    if m:
        check("fixture MUST-FAIL", fail_n, m.group(1))
        check("fixture MUST-PASS", pass_n, m.group(2))
        check("fixture rows", rows, m.group(3))
    else:
        failures.append("skills-architecture.md: fixture-count sentence not found")
    m = re.search(r"(\d+) fixture rows: (\d+) MUST-FAIL, (\d+) MUST-PASS", skills)
    if m:
        check("table fixture rows", rows, m.group(1))
        check("table fixture MUST-FAIL", fail_n, m.group(2))
        check("table fixture MUST-PASS", pass_n, m.group(3))

    design = (ROOT / "alexandru-style" / "design-system.md").read_text(encoding="utf-8")
    ds_lines = len(design.splitlines())
    block = re.search(r"```css\s*:root\s*\{(.*?)\}\s*```", design, re.S)
    ds_tokens = len(re.findall(r"(--[a-z0-9-]+)\s*:", block.group(1))) if block else 0
    m = re.search(r"design-system\.md`, (\d+) lines with a (\d+)-token", skills)
    if m:
        check("design-system.md lines", ds_lines, m.group(1))
        check("design-system :root tokens", ds_tokens, m.group(2))
    else:
        failures.append("skills-architecture.md: design-system size claim not found")

    run_all = (ROOT / "run_all.sh").read_text(encoding="utf-8")
    n_controls = len(re.findall(r'^check "', run_all, re.M))
    m = re.search(r"all (\w+) controls in their declared direction", skills)
    if m:
        check("run_all.sh controls (skills article)", n_controls, m.group(1))
    m = re.search(r"ALL GREEN \((\d+)/(\d+) controls\)", skills)
    if m:
        check("mermaid controls total", n_controls, m.group(2))
        check("mermaid controls passing", n_controls, m.group(1))
    m = re.search(r"(\d+) controls \+ (\d+) unit tests", agentic)
    if m:
        check("run_all.sh controls (agentic article)", n_controls, m.group(1))
        unit = sum(
            len(re.findall(r"def test_", p.read_text(encoding="utf-8")))
            for p in sorted((ROOT / "tests").glob("test_*.py"))
        )
        check("unit tests in tests/", unit, m.group(2))

    m = re.search(r"Combines (\d+) versioned regex patterns", agentic)
    if m:
        check("agentic patterns total", len(phrases), m.group(1))
    m = re.search(r"(\d+) medium patterns require human", agentic)
    if m:
        check("agentic patterns medium", sev["medium"], m.group(1))

    corrections = [
        json.loads(line)
        for line in (ROOT / "anti-ai" / "examples" / "corrections.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    uncaught = sum(1 for c in corrections if not c.get("scanner_caught"))
    m = re.search(r"(\d+) of the (\d+) entries in the corrections log", agentic)
    if m:
        check("corrections uncaught", uncaught, m.group(1))
        check("corrections total", len(corrections), m.group(2))

    with (ROOT / "evals" / "triggers.csv").open(encoding="utf-8") as fh:
        n_prompts = sum(1 for _ in csv.DictReader(fh))
    m = re.search(r"across (\d+) prompts to measure that drift", agentic)
    if m:
        check("evals trigger prompts", n_prompts, m.group(1))

    if failures:
        for f in failures:
            print("STATS FAIL:", f)
        return 1
    print(f"article stats: all quoted numbers match the repo ({n_controls} controls, {len(phrases)} patterns, {rows} fixture rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
