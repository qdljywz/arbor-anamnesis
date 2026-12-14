"""Qwen Direct vs Qwen+Deliberation on public CMB-Exam MCQ (auto-scored accuracy)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import typer
from rich.console import Console
from rich.table import Table

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from services.reasoner.llm import build_llm_client  # noqa: E402
from services.reasoner.medical_deliberation import MedicalDeliberationMCQ, answer_direct_mcq  # noqa: E402

app = typer.Typer(add_completion=False)
console = Console()


def load_cmb_exam(path: Path, limit: int = 0) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rows.append(json.loads(line))
            if limit and len(rows) >= limit:
                break
    return rows


def bootstrap_ci(correct: list[int], n_boot: int = 1000, seed: int = 42) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    arr = np.asarray(correct, dtype=float)
    means = [float(rng.choice(arr, size=len(arr), replace=True).mean()) for _ in range(n_boot)]
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(lo), float(hi)


@app.command()
def main(
    data: Path = typer.Option(ROOT / "datasets" / "public" / "cmb" / "cmb_exam_val.jsonl"),
    limit: int = typer.Option(50, help="Number of questions"),
    rollouts: int = typer.Option(3),
    single_only: bool = typer.Option(True, help="Keep only single-letter gold answers"),
    out: Path = typer.Option(ROOT / "reports" / "scorecard_cmb_exam_qwen.json"),
) -> None:
    if not os.getenv("AA_LLM_BASE_URL"):
        console.print("[red]Need AA_LLM_BASE_URL for real Qwen run[/red]")
        raise typer.Exit(2)
    os.environ["AA_LLM_MODE"] = "llm"

    if not data.exists():
        console.print(f"[red]Missing {data}. Run dataset download first.[/red]")
        raise typer.Exit(2)

    items = load_cmb_exam(data, limit=0)
    if single_only:
        items = [r for r in items if len(str(r.get("answer") or "").strip()) == 1]
    if limit:
        items = items[:limit]
    llm = build_llm_client()
    deliberate = MedicalDeliberationMCQ(llm, rollouts=rollouts)

    results = {"direct": [], "deliberate": []}
    details = []

    for i, row in enumerate(items):
        q = row.get("question") or row.get("Question") or ""
        options = row.get("option") or row.get("options") or {}
        if isinstance(options, list):
            options = {chr(65 + j): str(x) for j, x in enumerate(options)}
        gold = str(row.get("answer") or row.get("Answer") or "").strip().upper()
        meta = f"{row.get('exam_type','')} / {row.get('exam_class','')} / {row.get('exam_subject','')}"

        d_ans, d_stats = answer_direct_mcq(llm, q, options, exam_meta=meta)
        r_ans, r_stats = deliberate.answer(q, options, exam_meta=meta)

        d_ok = int(d_ans == gold) if len(gold) == 1 else int(d_ans is not None and d_ans in gold)
        r_ok = int(r_ans == gold) if len(gold) == 1 else int(r_ans is not None and r_ans in gold)
        results["direct"].append(d_ok)
        results["deliberate"].append(r_ok)
        details.append(
            {
                "id": row.get("id", i),
                "gold": gold,
                "direct": d_ans,
                "deliberate": r_ans,
                "direct_ok": d_ok,
                "deliberate_ok": r_ok,
            }
        )
        console.print(
            f"[{i+1}/{len(items)}] gold={gold} direct={d_ans}({'Y' if d_ok else 'N'}) "
            f"deliberate={r_ans}({'Y' if r_ok else 'N'})"
        )

    r_fix = sum(1 for a, b in zip(results["direct"], results["deliberate"]) if a == 0 and b == 1)
    r_broke = sum(1 for a, b in zip(results["direct"], results["deliberate"]) if a == 1 and b == 0)
    both_ok = sum(1 for a, b in zip(results["direct"], results["deliberate"]) if a == 1 and b == 1)
    both_bad = sum(1 for a, b in zip(results["direct"], results["deliberate"]) if a == 0 and b == 0)
    disc = r_fix + r_broke
    if disc == 0:
        mcnemar_p = 1.0
    else:
        from math import comb

        k = min(r_fix, r_broke)
        mcnemar_p = min(1.0, 2.0 * sum(comb(disc, i) for i in range(0, k + 1)) / (2**disc))

    report = {
        "is_real_llm_run": True,
        "model": os.getenv("AA_LLM_MODEL"),
        "base_url": os.getenv("AA_LLM_BASE_URL"),
        "dataset": str(data),
        "n": len(items),
        "rollouts": rollouts,
        "direct_accuracy": float(np.mean(results["direct"])) if results["direct"] else 0.0,
        "deliberate_accuracy": float(np.mean(results["deliberate"])) if results["deliberate"] else 0.0,
        "direct_ci95": list(bootstrap_ci(results["direct"])),
        "deliberate_ci95": list(bootstrap_ci(results["deliberate"])),
        "delta_deliberate_minus_direct": float(
            np.mean(results["deliberate"]) - np.mean(results["direct"])
        ),
        "paired": {
            "both_correct": both_ok,
            "both_wrong": both_bad,
            "deliberate_fixed": r_fix,
            "deliberate_broke": r_broke,
            "mcnemar_exact_p_two_sided": mcnemar_p,
        },
        "details": details,
        "disclaimer": "Public MCQ research eval. Not clinical validation.",
    }

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    table = Table(title="CMB-Exam: Qwen Direct vs Qwen+Deliberation")
    table.add_column("Method")
    table.add_column("Accuracy")
    table.add_column("95% CI")
    table.add_row(
        "qwen_direct",
        f"{report['direct_accuracy']:.3f}",
        f"[{report['direct_ci95'][0]:.3f}, {report['direct_ci95'][1]:.3f}]",
    )
    table.add_row(
        "qwen_deliberate",
        f"{report['deliberate_accuracy']:.3f}",
        f"[{report['deliberate_ci95'][0]:.3f}, {report['deliberate_ci95'][1]:.3f}]",
    )
    console.print(table)
    console.print(f"delta(deliberate-direct)={report['delta_deliberate_minus_direct']:+.3f}")
    console.print(f"Wrote {out}")


if __name__ == "__main__":
    app()
