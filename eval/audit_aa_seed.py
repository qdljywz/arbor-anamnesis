"""Audit AA-Outpatient-Bench gold-label consistency (no LLM)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from arbor_anamnesis.bench import load_bench  # noqa: E402
from arbor_anamnesis.kb import detect_red_flags, min_urgency_for_flags  # noqa: E402
from arbor_anamnesis.schemas import URGENCY_ORDER  # noqa: E402

OUT = ROOT / "reports" / "AA_SEED_AUDIT.md"


def main() -> None:
    cases = load_bench(ROOT / "datasets" / "aa_outpatient_bench" / "cases.jsonl")
    issues = []
    for c in cases[:40]:
        text = f"{c.patient_opening}\n{c.vignette}"
        tool_hits = {h[0] for h in detect_red_flags(text)}
        gold = set(c.red_flags)
        forced = min_urgency_for_flags(list(gold))
        if gold and forced and URGENCY_ORDER[c.urgency] < URGENCY_ORDER[forced]:
            issues.append(
                {
                    "case_id": c.case_id,
                    "type": "urgency_below_flag_min",
                    "urgency": c.urgency.value,
                    "forced": forced.value,
                    "flags": [f.value for f in gold],
                }
            )
        if gold - tool_hits:
            issues.append(
                {
                    "case_id": c.case_id,
                    "type": "gold_flag_not_detected_by_tool",
                    "missing": [f.value for f in (gold - tool_hits)],
                }
            )
        if ("red_flag" in c.tags) and not gold:
            issues.append({"case_id": c.case_id, "type": "tag_red_flag_without_gold_flags"})
        if gold and not c.diff_dx_top:
            issues.append({"case_id": c.case_id, "type": "flags_without_diff_dx"})

    lines = [
        "# AA-40 seed audit",
        "",
        f"- scanned: first 40 of {len(cases)}",
        f"- issues: {len(issues)}",
        "",
        "## Findings",
        "",
    ]
    if not issues:
        lines.append("- No consistency issues found under current rules.")
    for it in issues:
        lines.append(f"- `{it['case_id']}` · `{it['type']}` · {json.dumps(it, ensure_ascii=False)}")
    lines += [
        "",
        "## Notes",
        "",
        "- Tool detector uses kb/red_flags.yaml v0.2 (strong/weak + severity cues).",
        "- This audit improves procedural transparency; it is not clinician certification.",
        "",
    ]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUT} issues={len(issues)}")


if __name__ == "__main__":
    main()
