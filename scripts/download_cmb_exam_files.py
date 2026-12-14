"""Download CMB-Exam test JSON files only (avoid HF datasets schema merge bug)."""

from __future__ import annotations

import json
import os
from pathlib import Path

from huggingface_hub import hf_hub_download, list_repo_files

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "datasets" / "public" / "cmb"
OUT.mkdir(parents=True, exist_ok=True)

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HOME", str(ROOT / ".hf-cache"))


def main() -> None:
    repo = "FreedomIntelligence/CMB"
    files = list_repo_files(repo, repo_type="dataset")
    exam_test = [
        f
        for f in files
        if f.startswith("CMB-Exam/") and "test" in f.lower() and f.endswith(".json")
    ]
    if not exam_test:
        # broader
        exam_test = [f for f in files if "CMB-Exam" in f and f.endswith(".json") and "train" not in f.lower()]
    print("candidates:", len(exam_test))
    print("\n".join(exam_test[:30]))

    out = OUT / "cmb_exam.jsonl"
    n = 0
    with out.open("w", encoding="utf-8") as w:
        for rel in exam_test:
            local = hf_hub_download(repo_id=repo, repo_type="dataset", filename=rel)
            with open(local, encoding="utf-8") as f:
                data = json.load(f)
            rows = data if isinstance(data, list) else [data]
            for row in rows:
                if not isinstance(row, dict):
                    continue
                if "question" not in row and "option" not in row:
                    continue
                w.write(json.dumps(row, ensure_ascii=False) + "\n")
                n += 1
    print(f"Wrote {n} rows -> {out}")


if __name__ == "__main__":
    main()
