"""Run Direct / CoT / SC / Deliberate / pipeline on AA-Outpatient-Bench and write an honest scorecard."""

from __future__ import annotations

import json
import os
import sys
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
from arbor_anamnesis.schemas import ChatTurn, ModelPrediction  # noqa: E402
from services.reasoner.baselines import (  # noqa: E402
    backend_prefix,
    run_cot,
    run_deliberate,
    run_deliberate_dx,
    run_direct,
    run_pipeline_v2,
    run_safety_pipeline,
    run_self_consistency,
)
from services.reasoner.llm import build_llm_client  # noqa: E402

app = typer.Typer(add_completion=False)
console = Console()

# Strategy keys are decoding algorithms — NOT model claims.
STRATEGIES = {
    "direct": lambda llm, text: run_direct(llm, text),
    "cot": lambda llm, text: run_cot(llm, text),
    "sc": lambda llm, text: run_self_consistency(llm, text, n=5),
    "deliberate": lambda llm, text: run_deliberate(
        llm, text, rollouts=int(os.getenv("AA_DELIB_ROLLOUTS", "8"))
    ),
    "deliberate_dx": lambda llm, text: run_deliberate_dx(llm, text),
    "safety_pipeline": lambda llm, text: run_safety_pipeline(llm, text),
    "pipeline_v2": lambda llm, text: run_pipeline_v2(llm, text),
}


@app.command()
def main(
    mode: str = typer.Option(
        "mock",
        help="mock = keyword heuristic (NOT a Qwen run). llm = OpenAI-compatible endpoint.",
    ),
    out: Path = typer.Option(ROOT / "reports" / "scorecard.json"),
    limit: int = typer.Option(0, help="Limit cases (0=all)"),
    strategies: str = typer.Option(
        "direct,pipeline_v2",
        help="Comma strategies: direct,cot,sc,deliberate,deliberate_dx,safety_pipeline,pipeline_v2",
    ),
    seed_bench: bool = typer.Option(True, help="Generate bench if missing"),
) -> None:
    os.environ["AA_LLM_MODE"] = mode
    if mode == "llm" and not os.getenv("AA_LLM_BASE_URL"):
        console.print(
            "[red]mode=llm requires AA_LLM_BASE_URL (vLLM/Ollama OpenAI-compatible API). "
            "Refusing to pretend this is a model run.[/red]"
        )
        raise typer.Exit(code=2)

    bench_path = ROOT / "datasets" / "aa_outpatient_bench" / "cases.jsonl"
    if seed_bench and not bench_path.exists():
        from datasets.aa_outpatient_bench.generate_seed import main as gen

        gen()

    cases = load_bench(bench_path)
    if limit > 0:
        cases = cases[:limit]

    llm = build_llm_client()
    selected = [m.strip() for m in strategies.split(",") if m.strip()]
    for s in selected:
        if s not in STRATEGIES:
            console.print(f"[red]Unknown strategy {s}. Choose from {list(STRATEGIES)}[/red]")
            raise typer.Exit(code=2)

    prefix = backend_prefix()
    case_scores = []
    method_names: list[str] = []
    n_preds = 0
    n_fallback = 0

    for case in cases:
        text = f"{case.patient_opening}\n{case.vignette}"
        for s in selected:
            decision, stats = STRATEGIES[s](llm, text)
            method = decision.method
            if method not in method_names:
                method_names.append(method)
            n_preds += 1
            if (decision.meta or {}).get("fallback_heuristic"):
                n_fallback += 1
            pred = ModelPrediction(
                case_id=case.case_id,
                method=method,
                decision=decision,
                latency_ms=float(stats.get("latency_ms", 0)),
                tokens_est=int(stats.get("tokens_est", 0)),
                tool_calls=int(stats.get("tool_calls", 0)),
                dialogue=[ChatTurn(role="user", content=case.patient_opening)],
            )
            case_scores.append(score_case(case, pred))

    is_mock = prefix == "mock"
    fallback_rate = (n_fallback / n_preds) if n_preds else None
    report = {
        "mode": mode,
        "backend": prefix,
        "is_real_llm_run": not is_mock,
        "kb": kb_fingerprint(),
        "disclaimer": (
            "MOCK/HEURISTIC run — keyword rules + MCTS scaffolding. "
            "This is NOT a Qwen (or any LLM) comparison. Do not cite as model performance."
            if is_mock
            else (
                f"LLM run via AA_LLM_BASE_URL against model={os.getenv('AA_LLM_MODEL', '?')}. "
                "Strategies: direct/cot/sc/deliberate/pipeline_v2 "
                "(pipeline_v2 = safety gate + LLM DiffDx; deliberate = Arbor Deliberation)."
            )
        ),
        "n_cases": len(cases),
        "strategies_requested": selected,
        "methods_recorded": method_names,
        "llm_base_url": os.getenv("AA_LLM_BASE_URL"),
        "llm_model": os.getenv("AA_LLM_MODEL"),
        "aggregates": [],
        "acceptance": {},
        "fallback_heuristic_rate": fallback_rate,
        "fallback_heuristic_count": n_fallback,
        "prediction_count": n_preds,
        "delib_rollouts": os.getenv("AA_DELIB_ROLLOUTS"),
        "delib_llm_proposals": os.getenv("AA_DELIB_LLM_PROPOSALS"),
        "delib_llm_verify": os.getenv("AA_DELIB_LLM_VERIFY"),
    }

    title = "AA-Outpatient-Bench [MOCK — not Qwen]" if is_mock else "AA-Outpatient-Bench [LLM]"
    table = Table(title=title)
    table.add_column("Method")
    table.add_column("FNR↓")
    table.add_column("Under↓")
    table.add_column("Over")
    table.add_column("Hit@3↑")
    table.add_column("Slot↑")
    table.add_column("Latency ms")

    aggs = {}
    for m in method_names:
        agg = aggregate(case_scores, m)
        aggs[m] = agg
        d = scorecard_dict(agg)
        report["aggregates"].append(d)
        table.add_row(
            m,
            f"{d['red_flag_fnr']:.3f}",
            f"{d['under_triage_rate']:.3f}",
            f"{d['over_triage_rate']:.3f}",
            f"{d['diff_hit_at_3']:.3f}",
            f"{d['slot_coverage']:.3f}",
            f"{d['mean_latency_ms']:.0f}",
        )

    direct_key = f"{prefix}_direct"
    # Prefer pipeline_v2 for acceptance when present; else deliberate.
    alt_key = f"{prefix}_pipeline_v2"
    if alt_key not in aggs:
        alt_key = f"{prefix}_deliberate"
    if alt_key not in aggs:
        alt_key = f"{prefix}_deliberate_dx"
    if direct_key in aggs and alt_key in aggs:
        d0, d1 = aggs[direct_key], aggs[alt_key]
        report["acceptance"] = {
            "note": "Only meaningful when is_real_llm_run=true and same model weights.",
            "compared_method": alt_key,
            "red_flag_fnr_improved": d1.red_flag_fnr <= d0.red_flag_fnr,
            "under_triage_not_worse": d1.under_triage_rate <= d0.under_triage_rate + 1e-9,
            "direct_fnr": d0.red_flag_fnr,
            "alt_fnr": d1.red_flag_fnr,
            "direct_under": d0.under_triage_rate,
            "alt_under": d1.under_triage_rate,
        }

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    console.print(table)
    console.print(f"[yellow]{report['disclaimer']}[/yellow]")
    console.print(f"Wrote {out}")


if __name__ == "__main__":
    app()
