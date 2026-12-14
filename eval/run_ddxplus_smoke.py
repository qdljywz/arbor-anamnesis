"""
Lightweight DDXPlus extrapolation smoke (no outpatient red-flag labels).
Uses heuristic DiffDx overlap against PATHOLOGY on a small English slice.
This is supplementary authority evidence, not the outpatient main claim.
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from services.reasoner.llm import heuristic_decision  # noqa: E402

SRC = ROOT / "datasets" / "public" / "ddxplus" / "validate_2k.jsonl"
OUT = ROOT / "reports" / "DDXPLUS_EXTRAPOLATION.md"


def main(n: int = 40, seed: int = 42) -> None:
    if not SRC.exists():
        OUT.write_text("# DDXPlus extrapolation\n\n- status: missing validate_2k.jsonl\n", encoding="utf-8")
        print("missing", SRC)
        return
    rows = [json.loads(x) for x in SRC.read_text(encoding="utf-8").splitlines() if x.strip()]
    rng = random.Random(seed)
    sample = rng.sample(rows, k=min(n, len(rows)))
    hits = 0
    for r in sample:
        path = str(r.get("PATHOLOGY") or "")
        ev = str(r.get("INITIAL_EVIDENCE") or r.get("EVIDENCES") or "")[:1200]
        # English evidences; heuristic is Chinese-oriented — use pathology token containment soft check
        d = heuristic_decision(ev + "\n" + path, method="ddx_smoke")
        pred_names = " ".join(x.name.lower() for x in d.diff_dx)
        gold = path.lower()
        ok = bool(gold) and (gold in pred_names or any(tok and tok in pred_names for tok in gold.replace("_", " ").split()[:3]))
        # Count as hit if any overlapping alphanumeric token length>=4
        g_toks = {t for t in gold.replace("_", " ").split() if len(t) >= 4}
        p_toks = set(pred_names.replace("/", " ").split())
        ok = bool(g_toks & p_toks) or ok
        hits += int(ok)
    rate = hits / max(1, len(sample))
    md = f"""# DDXPlus extrapolation (smoke)

| field | value |
|------|------|
| source | `{SRC.as_posix()}` |
| n | {len(sample)} |
| method | heuristic_decision smoke (not Qwen outpatient pipeline) |
| rough token-overlap hit | {rate:.3f} |

## Interpretation

- DDXPlus is a **public** differential dataset (English structured evidences).
- This smoke check only shows the artifact is loadable and a naive overlap baseline runs.
- It does **not** replace AA-Outpatient-Bench as the outpatient business conclusion.
- Full Qwen pipeline transfer would need evidence→Chinese vignette adaptation (out of this smoke).

## Status

- downloaded: yes (validate_2k)
- STCC / CMB download: failed in this environment (HF cache path issues)
"""
    OUT.write_text(md, encoding="utf-8")
    print(f"Wrote {OUT} hit={rate:.3f}")


if __name__ == "__main__":
    main()
