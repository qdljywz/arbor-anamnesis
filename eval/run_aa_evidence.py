"""
AA-Outpatient-Bench evidence suite: Direct + pipeline ablations + optional Deliberation.

Writes JSON scorecard and a markdown evidence summary with pairwise deltas.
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
from arbor_anamnesis.schemas import ChatTurn, ModelPrediction  # noqa: E402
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


@app.command()
def main(
    limit: int = typer.Option(40, help="Use first N AA cases (seed vignettes)"),
    strategies: str = typer.Option(
        "direct,safety_pipeline,pipeline_v2",
        help="Default excludes sparring (slower, worse Hit@3 than v2 on AA-40).",
    ),
    out_json: Path = typer.Option(ROOT / "reports" / "scorecard_aa_fast.json"),
    out_md: Path = typer.Option(ROOT / "reports" / "AA_EVIDENCE_REPORT.md"),
) -> None:
    if not os.getenv("AA_LLM_BASE_URL"):
        console.print("[red]Need AA_LLM_BASE_URL[/red]")
        raise typer.Exit(2)
    os.environ["AA_LLM_MODE"] = "llm"

    cases = load_bench(ROOT / "datasets" / "aa_outpatient_bench" / "cases.jsonl")[:limit]
    llm = build_llm_client()
    selected = [s.strip() for s in strategies.split(",") if s.strip()]
    for s in selected:
        if s not in STRATEGIES:
            raise typer.Exit(f"Unknown strategy {s}")

    prefix = backend_prefix()
    case_scores = []
    method_names: list[str] = []

    for i, case in enumerate(cases):
        text = f"{case.patient_opening}\n{case.vignette}"
        console.print(f"[cyan]case {i+1}/{len(cases)} {case.case_id}[/cyan]")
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
            case_scores.append(score_case(case, pred))

    aggregates = []
    by_method = {}
    table = Table(title=f"AA evidence suite n={len(cases)}")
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

    # Ablation interpretation helpers
    v2 = by_method.get(f"{prefix}_pipeline_v2")
    pipe = by_method.get(f"{prefix}_safety_pipeline")
    delib = by_method.get(f"{prefix}_deliberate_dx")
    spar = by_method.get(f"{prefix}_pipeline_sparring")
    ablation_notes = []
    if v2 and pipe:
        ablation_notes.append(
            f"LLM DiffDx vs rule-only gate (FNR): v2={v2['red_flag_fnr']:.3f}, "
            f"pipeline={pipe['red_flag_fnr']:.3f}, Δ(v2-pipe)={v2['red_flag_fnr']-pipe['red_flag_fnr']:+.3f}"
        )
        ablation_notes.append(
            f"Hit@3: v2={v2['diff_hit_at_3']:.3f}, pipeline={pipe['diff_hit_at_3']:.3f}, "
            f"Δ={v2['diff_hit_at_3']-pipe['diff_hit_at_3']:+.3f}"
        )
    if v2 and spar:
        ablation_notes.append(
            f"Sparring vs v2 (Hit@3): spar={spar['diff_hit_at_3']:.3f}, "
            f"v2={v2['diff_hit_at_3']:.3f}, Δ={spar['diff_hit_at_3']-v2['diff_hit_at_3']:+.3f}"
        )
    if v2 and delib:
        ablation_notes.append(
            f"Deliberation vs v2 (Hit@3): delib={delib['diff_hit_at_3']:.3f}, "
            f"v2={v2['diff_hit_at_3']:.3f}, Δ={delib['diff_hit_at_3']-v2['diff_hit_at_3']:+.3f}"
        )

    report = {
        "is_real_llm_run": True,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "model": os.getenv("AA_LLM_MODEL"),
        "base_url": os.getenv("AA_LLM_BASE_URL"),
        "kb": kb_fingerprint(),
        "n_cases": len(cases),
        "strategies": selected,
        "rollouts": int(os.getenv("AA_DELIB_ROLLOUTS", "4")),
        "aggregates": aggregates,
        "vs_direct": comparisons,
        "ablation_notes": ablation_notes,
        "disclaimer": (
            "AA-Outpatient-Bench synthetic vignettes. "
            "pipeline_v2 = safety gate + LLM DiffDx; "
            "pipeline_sparring = propose/attack/revise; "
            "deliberate_* = Arbor Deliberation test-time search. "
            "Not clinical validation."
        ),
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    md = f"""# AA-Outpatient-Bench 证据报告

| 字段 | 值 |
|------|----|
| 时间 | {report['created_at']} |
| 模型 | {report['model']} |
| N | {report['n_cases']} |
| rollouts | {report['rollouts']} |
| 真实性 | `is_real_llm_run=true` |

## 1. 主结果表

{_md_table(aggregates)}

## 2. 相对 Direct 的变化

| method | ΔFNR | Δunder | ΔHit@3 | Δslot | FNR↓? | under不升? |
|--------|------|--------|--------|-------|-------|------------|
"""
    for m, c in comparisons.items():
        md += (
            f"| {m} | {c['delta_fnr']:+.3f} | {c['delta_under']:+.3f} | "
            f"{c['delta_hit3']:+.3f} | {c['delta_slot']:+.3f} | "
            f"{c['fnr_improved']} | {c['under_not_worse']} |\n"
        )

    md += """
## 3. 消融解读（回答「增益从哪来」）

"""
    for note in ablation_notes:
        md += f"- {note}\n"

    md += """
### 条件含义

| 条件 | 含义 |
|------|------|
| `direct` | 单次 LLM 结构化输出 |
| `safety_pipeline` | 固定安全流水线（规则，无 LLM DiffDx） |
| `pipeline_v2` | 安全闸门 + LLM DiffDx |
| `pipeline_sparring` | 安全闸门 + 生成/攻击/修订自博弈 |
| `deliberate_dx` / `deliberate_bon` | 双目标测试时搜索（晋级用） |

## 4. 泛化边界

- 合成 vignette，非真实多轮对话
- ASK 不产生新患者信息（槽位来自 vignette 记账）
- N 仍有限；外分布 / 医生抽检未做
- 主系统目标：FNR 不回升的同时抬 Hit@3（帕累托）

## 5. 产物

- JSON: `{out_json}`
""".replace("{out_json}", str(out_json).replace("\\", "/"))

    out_md.write_text(md, encoding="utf-8")
    console.print(f"Wrote {out_json}")
    console.print(f"Wrote {out_md}")
    for note in ablation_notes:
        console.print(f"[yellow]{note}[/yellow]")


if __name__ == "__main__":
    app()
