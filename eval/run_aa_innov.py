"""
Fast + innovation evidence suite (pipeline-first, sparring, escalate pack).

Default strategies are cheap. Deliberation paths only run on disagreement pack
when --pack is set.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from arbor_anamnesis.bench import load_bench  # noqa: E402
from arbor_anamnesis.kb import kb_fingerprint  # noqa: E402
from arbor_anamnesis.metrics import aggregate, score_case, scorecard_dict  # noqa: E402
from arbor_anamnesis.schemas import ChatTurn, ModelPrediction, Urgency  # noqa: E402
from services.reasoner.baselines import (  # noqa: E402
    backend_prefix,
    run_deliberate_bon,
    run_deliberate_dx,
    run_direct,
    run_pipeline_sparring,
    run_pipeline_v2,
    run_safety_pipeline,
)
from services.reasoner.llm import build_llm_client  # noqa: E402

app = typer.Typer(add_completion=False)
console = Console()

STRATEGIES = {
    "direct": lambda llm, text: run_direct(llm, text),
    "safety_pipeline": lambda llm, text: run_safety_pipeline(llm, text),
    "pipeline_v2": lambda llm, text: run_pipeline_v2(llm, text),
    "pipeline_sparring": lambda llm, text: run_pipeline_sparring(llm, text),
    "deliberate_dx": lambda llm, text: run_deliberate_dx(llm, text),
    "deliberate_bon": lambda llm, text: run_deliberate_bon(llm, text),
}

URGENCY_ORDER = {
    Urgency.OBSERVE: 0,
    Urgency.OUTPATIENT_48H: 1,
    Urgency.SAME_DAY: 2,
    Urgency.EMS: 3,
}


def _md_table(rows: list[dict]) -> str:
    headers = ["method", "FNR↓", "under↓", "over", "Hit@3↑", "slot↑", "latency_ms", "FNR_CI95"]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for r in rows:
        ci = r.get("ci95", {}).get("red_flag_fnr", [None, None])
        ci_s = f"[{ci[0]:.3f}, {ci[1]:.3f}]" if ci[0] is not None else "—"
        lines.append(
            "| "
            + " | ".join(
                [
                    r["method"],
                    f"{r['red_flag_fnr']:.3f}",
                    f"{r['under_triage_rate']:.3f}",
                    f"{r['over_triage_rate']:.3f}",
                    f"{r['diff_hit_at_3']:.3f}",
                    f"{r['slot_coverage']:.3f}",
                    f"{r['mean_latency_ms']:.0f}",
                    ci_s,
                ]
            )
            + " |"
        )
    return "\n".join(lines)


def _md_deep_table(rows: list[dict]) -> str:
    headers = [
        "method",
        "P",
        "F1",
        "critFNR↓",
        "Hit@1",
        "Hit@3strict",
        "dept",
        "underSev",
        "FA↓",
        "Hit3|RF",
        "Hit3|nonRF",
    ]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for r in rows:
        lines.append(
            "| "
            + " | ".join(
                [
                    r["method"],
                    f"{r.get('red_flag_precision', 0):.3f}",
                    f"{r.get('red_flag_f1', 0):.3f}",
                    f"{r.get('critical_flag_fnr', 0):.3f}",
                    f"{r.get('diff_hit_at_1', 0):.3f}",
                    f"{r.get('diff_hit_at_3_strict', 0):.3f}",
                    f"{r.get('dept_hit', 0):.3f}",
                    f"{r.get('mean_under_severity', 0):.3f}",
                    f"{r.get('false_alarm_rate', 0):.3f}",
                    f"{r.get('hit3_on_red_flag_cases', 0):.3f}",
                    f"{r.get('hit3_on_non_red_flag_cases', 0):.3f}",
                ]
            )
            + " |"
        )
    return "\n".join(lines)


def _pareto_notes(by_method: dict[str, dict], baseline_key: str) -> list[str]:
    notes = []
    base = by_method.get(baseline_key)
    if not base:
        return notes
    for m, d in by_method.items():
        if m == baseline_key:
            continue
        fnr_ok = d["red_flag_fnr"] <= base["red_flag_fnr"] + 1e-9
        hit_up = d["diff_hit_at_3"] > base["diff_hit_at_3"] + 1e-9
        if fnr_ok and hit_up:
            notes.append(
                f"Pareto improve vs {baseline_key}: {m} "
                f"(FNR {d['red_flag_fnr']:.3f}≤{base['red_flag_fnr']:.3f}, "
                f"Hit@3 {d['diff_hit_at_3']:.3f}>{base['diff_hit_at_3']:.3f})"
            )
        else:
            notes.append(
                f"Tradeoff vs {baseline_key}: {m} "
                f"FNR={d['red_flag_fnr']:.3f} Hit@3={d['diff_hit_at_3']:.3f}"
            )
    return notes


@app.command()
def main(
    limit: int = typer.Option(40, help="AA cases (ignored if --pack)"),
    strategies: str = typer.Option(
        "direct,safety_pipeline,pipeline_v2",
        help="Default: v2 wins Pareto on AA-40; add sparring/deliberate_* explicitly",
    ),
    pack: Path | None = typer.Option(
        None, help="Optional disagreement pack jsonl; if set, only those case_ids"
    ),
    out_json: Path = typer.Option(ROOT / "reports" / "scorecard_aa_innov.json"),
    out_md: Path = typer.Option(ROOT / "reports" / "AA_INNOV_REPORT.md"),
) -> None:
    if not os.getenv("AA_LLM_BASE_URL"):
        console.print("[red]Need AA_LLM_BASE_URL[/red]")
        raise typer.Exit(2)
    os.environ["AA_LLM_MODE"] = "llm"

    all_cases = load_bench(ROOT / "datasets" / "aa_outpatient_bench" / "cases.jsonl")
    if pack and pack.exists():
        ids = {
            json.loads(line)["case_id"]
            for line in pack.read_text(encoding="utf-8").splitlines()
            if line.strip()
        }
        cases = [c for c in all_cases if c.case_id in ids]
        console.print(f"[cyan]Using pack n={len(cases)} from {pack}[/cyan]")
    else:
        cases = all_cases[:limit]

    llm = build_llm_client()
    selected = [s.strip() for s in strategies.split(",") if s.strip()]
    for s in selected:
        if s not in STRATEGIES:
            raise typer.Exit(f"Unknown strategy {s}; choose from {list(STRATEGIES)}")

    prefix = backend_prefix()
    case_scores = []
    method_names: list[str] = []
    per_case: list[dict] = []

    for i, case in enumerate(cases):
        text = f"{case.patient_opening}\n{case.vignette}"
        console.print(f"[cyan]case {i+1}/{len(cases)} {case.case_id}[/cyan]")
        row = {"case_id": case.case_id}
        for s in selected:
            decision, stats = STRATEGIES[s](llm, text)
            method = decision.method
            if method not in method_names:
                method_names.append(method)
            pred = ModelPrediction(
                case_id=case.case_id,
                method=method,
                decision=decision,
                latency_ms=float(stats.get("latency_ms", 0)),
                tokens_est=int(stats.get("tokens_est", 0)),
                tool_calls=int(stats.get("tool_calls", 0)),
                dialogue=[ChatTurn(role="user", content=case.patient_opening)],
            )
            sc = score_case(case, pred)
            case_scores.append(sc)
            row[s] = {
                "urgency": decision.urgency.value,
                "fnr_case": sc.red_flag_fnr if hasattr(sc, "red_flag_fnr") else None,
                "hit3": sc.diff_hit_at_3 if hasattr(sc, "diff_hit_at_3") else None,
                "diff": [d.name for d in decision.diff_dx[:3]],
            }
        per_case.append(row)

    aggregates = []
    by_method = {}
    table = Table(title=f"AA innov suite n={len(cases)}")
    for col in ["Method", "FNR↓", "Under↓", "Over", "Hit@3↑", "Slot↑", "Latency"]:
        table.add_column(col)
    for m in method_names:
        agg = aggregate(case_scores, m)
        d = scorecard_dict(agg)
        aggregates.append(d)
        by_method[m] = d
        table.add_row(
            m,
            f"{d['red_flag_fnr']:.3f}",
            f"{d['under_triage_rate']:.3f}",
            f"{d['over_triage_rate']:.3f}",
            f"{d['diff_hit_at_3']:.3f}",
            f"{d['slot_coverage']:.3f}",
            f"{d['mean_latency_ms']:.0f}",
        )
    console.print(table)

    direct = by_method.get(f"{prefix}_direct")
    comparisons = {}
    if direct:
        for m, d in by_method.items():
            if m.endswith("_direct"):
                continue
            comparisons[m] = {
                "delta_fnr": d["red_flag_fnr"] - direct["red_flag_fnr"],
                "delta_under": d["under_triage_rate"] - direct["under_triage_rate"],
                "delta_hit3": d["diff_hit_at_3"] - direct["diff_hit_at_3"],
                "delta_slot": d["slot_coverage"] - direct["slot_coverage"],
                "fnr_improved": d["red_flag_fnr"] <= direct["red_flag_fnr"],
                "under_not_worse": d["under_triage_rate"] <= direct["under_triage_rate"] + 1e-12,
            }

    legacy = by_method.get(f"{prefix}_safety_pipeline")
    pareto = _pareto_notes(by_method, f"{prefix}_safety_pipeline") if legacy else []
    if direct:
        pareto += _pareto_notes(
            {k: v for k, v in by_method.items() if not k.endswith("_safety_pipeline")},
            f"{prefix}_direct",
        )

    report = {
        "is_real_llm_run": True,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "model": os.getenv("AA_LLM_MODEL"),
        "base_url": os.getenv("AA_LLM_BASE_URL"),
        "kb": kb_fingerprint(),
        "n_cases": len(cases),
        "strategies": selected,
        "pack": str(pack) if pack else None,
        "aggregates": aggregates,
        "vs_direct": comparisons,
        "pareto_notes": pareto,
        "disclaimer": (
            "AA-Outpatient-Bench synthetic vignettes. "
            "pipeline_v2 = safety gate + LLM DiffDx; "
            "optional strategies are experimental and not part of the public main table; "
            "deliberate_* = Arbor Deliberation test-time search (escalate). "
            "Not clinical validation."
        ),
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_json.parent / "innov_per_case.json").write_text(
        json.dumps(per_case, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    md = f"""# AA Innovation Evidence Report

| field | value |
|------|----|
| time | {report['created_at']} |
| model | {report['model']} |
| N | {report['n_cases']} |
| pack | {report['pack']} |

## Results

{_md_table(aggregates)}

## vs Direct

| method | ΔFNR | Δunder | ΔHit@3 | Δslot | FNR↓? | under OK? |
|--------|------|--------|--------|-------|-------|------------|
"""
    for m, c in comparisons.items():
        md += (
            f"| {m} | {c['delta_fnr']:+.3f} | {c['delta_under']:+.3f} | "
            f"{c['delta_hit3']:+.3f} | {c['delta_slot']:+.3f} | "
            f"{c['fnr_improved']} | {c['under_not_worse']} |\n"
        )
    md += "\n## Deep metrics\n\n"
    md += _md_deep_table(aggregates)
    md += "\n\n## Pareto / tradeoff notes\n\n"
    for note in pareto:
        md += f"- {note}\n"
    md += (
        "\n## Data authority\n\n"
        "See `reports/DATA_AUTHORITY.md`. AA-Outpatient-Bench is synthetic; "
        "auto labels are reproducible but not clinician-certified.\n"
        f"\n## Artifact\n\n- JSON: `{out_json.as_posix()}`\n"
    )
    out_md.write_text(md, encoding="utf-8")
    console.print(f"Wrote {out_json}")
    console.print(f"Wrote {out_md}")


if __name__ == "__main__":
    app()
