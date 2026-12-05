"""Structural-heuristic regression cases (the CSV fixtures only exercise phrase
patterns, because run_fixtures() calls scan(); these cover the heuristics).

Run: python3 tests/test_heuristics.py   -> exit 0 = all asserts hold.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import check_tells as ct  # noqa: E402

# The pre-fix snapshot paragraph: mirrored author summaries interleaved with
# answer sentences (19 / 11 / 23 / 10 words) - must fire the mirrored heuristic.
V1 = (
    "Gianpiero Petriglieri asks what a company does to people whose sense of who they are is still being formed. "
    "His answer: leadership happens where meaning, belonging and direction get made. "
    "Manfred Kets de Vries asks what happens when leaders and followers slide into old patterns: the leader gets adored, leaned on and feared. "
    "Both sides usually cannot see the pattern they are in."
)

# The fixed paragraph: varied shapes and lengths, no mirrored template - must stay clean.
V2 = (
    "Gianpiero Petriglieri starts from the person, not the org chart. "
    "He asks what a company does to people whose sense of who they are is still being formed, and his answer is that leadership happens where meaning, belonging and direction get made. "
    "Manfred Kets de Vries looks at the bond between leader and follower: when the two fall into old patterns, the leader adored, leaned on and feared, neither side usually sees the pattern they are in."
)

# Adjacent long pair (18-30 words each, both name-start) - must fire parallel_pair_long.
PAIR = (
    "Gianpiero Petriglieri asks what a company does to people whose sense of self is still being formed in the role. "
    "Manfred Kets de Vries asks what happens when leaders and followers fall into old patterns of control and fear."
)


def note_ids(text):
    notes = (
        ct.structural_heuristics(text, "x")
        + ct.parallel_list_notes(text, "x")
        + ct.mirrored_summary_notes(text, "x")
        + ct.house_style_notes(text, "x")
    )
    return {n["id"] for n in notes}


failures = []
if "list.mirrored_summaries" not in note_ids(V1):
    failures.append("V1 mirrored paragraph not caught: %s" % sorted(note_ids(V1)))
if "list.mirrored_summaries" in note_ids(V2):
    failures.append("V2 clean paragraph false-fired")
if "list.parallel_pair_long" not in note_ids(PAIR):
    failures.append("adjacent name pair not caught")
if "list.parallel_pair_long" in note_ids(V2):
    failures.append("V2 false-fired parallel_pair_long")

STAT3 = "Teams throw away 95% of drafts. Managers protect the 95% they discard. Nobody wants the 95% back."
STAT2 = "Teams throw away 95% of drafts. Later they keep the 95% they need for audits."
STAT_EXEMPT = (
    "Window hits 70% to 80% full. A predicted 80% means it fails 80% of the time. "
    "Lay judges agreed 80% of the time.\n"
    "| Metric | 80% |\n"
    "## Annex\n"
    "The study found 80% agreement and 75%–80% recall."
)
if "struct.repeated_stat" not in note_ids(STAT3):
    failures.append("figure repeated 3 times not caught")
if "struct.repeated_stat" in note_ids(STAT2):
    failures.append("figure repeated twice false-fired")
if "struct.repeated_stat" in note_ids(STAT_EXEMPT):
    failures.append("range/table/annex/same-sentence stat false-fired")

WORD5 = "A sharp drop. A sharper cut. The sharpest edge. It rose sharply. Another sharp turn."
WORD4 = "A sharp drop. A sharper cut. The sharpest edge. It rose sharply."
if "struct.repeated_word" not in note_ids(WORD5):
    failures.append("repeated intensifier 5 times not caught")
if "struct.repeated_word" in note_ids(WORD4):
    failures.append("repeated intensifier 4 times false-fired")

LONG_PROSE = " ".join(
    ["Teams run a thorough planning meeting every Monday morning before shipping any feature to paying customers across three separate regional clusters in production."] * 14
)
SHORT_PROSE = " ".join(["Teams ship code every Monday morning. They check the logs."] * 14)
if "house.avg_sentence" not in note_ids(LONG_PROSE):
    failures.append("long average prose sentence not caught")
if "house.avg_sentence" in note_ids(SHORT_PROSE):
    failures.append("short average prose sentence false-fired")

IMPERSONAL_1K = " ".join(["Teams ship small changes to production every single week without waiting for committees."] * 85)
ADDRESSED_1K = " ".join(["You ship small changes to production every week. Do you check your logs?"] * 85)
if "house.you_density" not in note_ids(IMPERSONAL_1K):
    failures.append("low you/your density not caught")
if "house.you_density" in note_ids(ADDRESSED_1K):
    failures.append("healthy you/your density false-fired")
if "house.no_questions" not in note_ids(IMPERSONAL_1K):
    failures.append("zero direct questions not caught")
if "house.no_questions" in note_ids(ADDRESSED_1K):
    failures.append("text with direct questions false-fired")

if failures:
    for f in failures:
        print("FAIL:", f)
    sys.exit(1)
print("heuristics: 15/15 cases in declared direction")
