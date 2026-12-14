"""AA-Outpatient-Bench loading utilities."""

from __future__ import annotations

import json
from pathlib import Path

from .schemas import BenchCase

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BENCH = ROOT / "datasets" / "aa_outpatient_bench" / "cases.jsonl"
CLINICIAN_BENCH = ROOT / "datasets" / "aa_outpatient_bench" / "cases.clinician_v1.jsonl"


def resolve_bench_path(path: Path | None = None) -> Path:
    if path is not None:
        return path
    if CLINICIAN_BENCH.exists():
        return CLINICIAN_BENCH
    return DEFAULT_BENCH


def load_bench(path: Path | None = None) -> list[BenchCase]:
    p = resolve_bench_path(path)
    cases: list[BenchCase] = []
    with p.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            cases.append(BenchCase.model_validate(json.loads(line)))
    return cases


def write_bench(cases: list[BenchCase], path: Path | None = None) -> None:
    p = path or DEFAULT_BENCH
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        for c in cases:
            f.write(c.model_dump_json() + "\n")