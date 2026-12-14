"""Stratified sample of bench cases for clinician calibration."""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from arbor_anamnesis.bench import load_bench  # noqa: E402


def main() -> None:
    cases = load_bench()
    # Prefer unique seed cases (exclude synthetic_expand) for first-pass review
    seeds = [c for c in cases if "synthetic_expand" not in c.tags]
    red = [c for c in seeds if c.red_flags]
    common = [c for c in seeds if not c.red_flags]
    rng = random.Random(42)
    sample = list(red)  # 100% red-flag
    n_common = max(1, int(0.2 * len(common)))
    sample += rng.sample(common, min(n_common, len(common)))
    out = ROOT / "datasets" / "aa_outpatient_bench" / "clinician_sample.jsonl"
    with out.open("w", encoding="utf-8") as f:
        for c in sample:
            row = c.model_dump(mode="json")
            row["annotation"] = {
                "annotator_id": "",
                "date": "",
                "confidence": "",
                "comments": "",
                "urgency_confirmed": None,
                "red_flags_confirmed": None,
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Wrote {len(sample)} cases for clinician review -> {out}")
    print(f"  red-flag: {len(red)}, sampled common: {min(n_common, len(common))}")


if __name__ == "__main__":
    main()