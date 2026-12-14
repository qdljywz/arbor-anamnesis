"""Download CMB-Exam via ModelScope or HF mirror into datasets/public/cmb/."""

from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "datasets" / "public" / "cmb"
OUT.mkdir(parents=True, exist_ok=True)


def from_modelscope() -> Path | None:
    try:
        from modelscope.msdatasets import MsDataset

        # CMB may be under FreedomIntelligence
        ds = MsDataset.load("CMB", subset_name="CMB-Exam", split="test")
        path = OUT / "cmb_exam.jsonl"
        n = 0
        with path.open("w", encoding="utf-8") as f:
            for row in ds:
                f.write(json.dumps(dict(row), ensure_ascii=False) + "\n")
                n += 1
        print(f"ModelScope CMB-Exam test: {n} -> {path}")
        return path
    except Exception as e:
        print("ModelScope path failed:", e)
        return None


def from_hf() -> Path | None:
    import os

    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    os.environ.setdefault("HF_HOME", str(Path(__file__).resolve().parents[1] / ".hf-cache"))
    try:
        from datasets import load_dataset

        # try common split names
        last = None
        for split in ("test", "validation", "train"):
            try:
                ds = load_dataset("FreedomIntelligence/CMB", "CMB-Exam", split=split)
                path = OUT / "cmb_exam.jsonl"
                n = 0
                with path.open("w", encoding="utf-8") as f:
                    for row in ds:
                        f.write(json.dumps(dict(row), ensure_ascii=False) + "\n")
                        n += 1
                        if n >= 5000 and split == "train":
                            break
                print(f"HF CMB-Exam {split}: {n} -> {path}")
                return path
            except Exception as e:
                last = e
                print(f"HF split {split} failed:", e)
        print("HF all failed:", last)
        return None
    except Exception as e:
        print("HF import/load failed:", e)
        return None


def from_github_raw_sample() -> Path | None:
    """Fallback: pull CMB clin already have; build tiny exam-like set is not ideal.
    Try cloning CMB data zip via mirror.
    """
    import subprocess
    import zipfile
    import io
    import urllib.request

    urls = [
        "https://ghproxy.net/https://github.com/FreedomIntelligence/CMB/archive/refs/heads/main.zip",
        "https://codeload.github.com/FreedomIntelligence/CMB/zip/refs/heads/main",
    ]
    for url in urls:
        try:
            print("TRY", url)
            with urllib.request.urlopen(url, timeout=120) as resp:
                data = resp.read()
            z = zipfile.ZipFile(io.BytesIO(data))
            # find exam json files
            names = [n for n in z.namelist() if "Exam" in n and n.endswith(".json")]
            print("zip members exam-ish:", names[:10], "total", len(z.namelist()))
            extracted = 0
            path = OUT / "cmb_exam.jsonl"
            with path.open("w", encoding="utf-8") as out:
                for name in z.namelist():
                    if not name.endswith(".json"):
                        continue
                    if "CMB-Exam" not in name and "exam" not in name.lower():
                        continue
                    if name.endswith("/"):
                        continue
                    try:
                        raw = z.read(name).decode("utf-8")
                        obj = json.loads(raw)
                        if isinstance(obj, list):
                            for row in obj:
                                if isinstance(row, dict) and ("question" in row or "option" in row):
                                    out.write(json.dumps(row, ensure_ascii=False) + "\n")
                                    extracted += 1
                        elif isinstance(obj, dict) and ("question" in obj or "option" in obj):
                            out.write(json.dumps(obj, ensure_ascii=False) + "\n")
                            extracted += 1
                    except Exception:
                        continue
            if extracted:
                print(f"GitHub zip extracted {extracted} -> {path}")
                return path
        except Exception as e:
            print("zip failed:", e)
    return None


def main() -> None:
    path = from_hf() or from_modelscope() or from_github_raw_sample()
    if not path:
        raise SystemExit("Failed to download CMB-Exam")
    # write count
    n = sum(1 for _ in path.open(encoding="utf-8"))
    print("lines:", n)


if __name__ == "__main__":
    main()
