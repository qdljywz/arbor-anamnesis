"""Download public medical datasets for Phase-2 (research use). Uses HF mirror / ModelScope."""

from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "datasets" / "public"
OUT.mkdir(parents=True, exist_ok=True)

# Prefer China-reachable endpoints
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")


def save_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def try_hf(name: str, config: str | None, split: str, limit: int | None = None):
    from datasets import load_dataset

    ds = load_dataset(name, config, split=split) if config else load_dataset(name, split=split)
    rows = []
    for i, row in enumerate(ds):
        rows.append(dict(row))
        if limit is not None and i + 1 >= limit:
            break
    return rows


def main() -> None:
    manifest = {"downloads": []}

    # 1) CMB-Clin (small, Chinese clinical cases) — high value for outpatient-like dialogue
    try:
        rows = try_hf("FreedomIntelligence/CMB", "CMB-Clin", "train")
        path = OUT / "cmb" / "cmb_clin.jsonl"
        save_jsonl(path, rows)
        manifest["downloads"].append({"name": "CMB-Clin", "path": str(path), "n": len(rows), "ok": True})
        print(f"CMB-Clin: {len(rows)} -> {path}")
    except Exception as e:
        manifest["downloads"].append({"name": "CMB-Clin", "ok": False, "error": str(e)[:300]})
        print("CMB-Clin FAILED:", e)

    # 2) CMB-Exam — prefer validation/test; fall back across split names
    exam_ok = False
    for split in ("validation", "val", "test", "train"):
        try:
            rows = try_hf("FreedomIntelligence/CMB", "CMB-Exam", split, limit=3000)
            path = OUT / "cmb" / f"cmb_exam_{split}_3k.jsonl"
            save_jsonl(path, rows)
            manifest["downloads"].append(
                {"name": f"CMB-Exam-{split}", "path": str(path), "n": len(rows), "ok": True}
            )
            print(f"CMB-Exam-{split}: {len(rows)} -> {path}")
            exam_ok = True
            break
        except Exception as e:
            last = e
            continue
    if not exam_ok:
        manifest["downloads"].append({"name": "CMB-Exam", "ok": False, "error": str(last)[:300]})
        print("CMB-Exam FAILED:", last)

    # 3) STCC telehealth triage vignettes (English triage labels; eval extrapolation)
    try:
        rows = try_hf(
            "schmitt-thompson-clinical-content/adult-after-hours-telehealth-triage-2026",
            None,
            "test",
        )
        path = OUT / "stcc_triage" / "test.jsonl"
        save_jsonl(path, rows)
        manifest["downloads"].append({"name": "STCC-triage", "path": str(path), "n": len(rows), "ok": True})
        print(f"STCC: {len(rows)} -> {path}")
    except Exception as e:
        manifest["downloads"].append({"name": "STCC-triage", "ok": False, "error": str(e)[:300]})
        print("STCC FAILED:", e)

    # 4) DDXPlus validate slice (differential / escalation style labels) — full train is huge
    try:
        rows = try_hf("aai530-group6/ddxplus", None, "validation", limit=2000)
        path = OUT / "ddxplus" / "validation_2k.jsonl"
        save_jsonl(path, rows)
        manifest["downloads"].append({"name": "DDXPlus-val-2k", "path": str(path), "n": len(rows), "ok": True})
        print(f"DDXPlus validation slice: {len(rows)} -> {path}")
    except Exception as e:
        # try alternate split name
        try:
            rows = try_hf("aai530-group6/ddxplus", None, "validate", limit=2000)
            path = OUT / "ddxplus" / "validate_2k.jsonl"
            save_jsonl(path, rows)
            manifest["downloads"].append(
                {"name": "DDXPlus-validate-2k", "path": str(path), "n": len(rows), "ok": True}
            )
            print(f"DDXPlus validate slice: {len(rows)} -> {path}")
        except Exception as e2:
            manifest["downloads"].append({"name": "DDXPlus", "ok": False, "error": str(e2)[:300]})
            print("DDXPlus FAILED:", e2)

    readme = OUT / "README.md"
    readme.write_text(
        """# Public datasets (research)

Downloaded for Arbor Anamnesis Phase-2 warm-start / extrapolation eval.

| Dataset | Role |
|---------|------|
| CMB-Clin / CMB-Exam | Chinese medical reasoning |
| STCC triage | English telehealth disposition labels |
| DDXPlus slice | Differential / patient evidence structures |

**Not** a substitute for AA-Outpatient-Bench clinician calibration.
**Not** for clinical deployment claims.
""",
        encoding="utf-8",
    )
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Wrote", OUT / "manifest.json")


if __name__ == "__main__":
    main()
