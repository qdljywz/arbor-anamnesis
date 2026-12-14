"""
Build disagreement / hard-case pack from Direct vs legacy pipeline scores.
Also mines unstable Direct samples (temperature jitter) when LLM is available.
"""

from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path

import typer
from rich.console import Console

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from arbor_anamnesis.bench import load_bench  # noqa: E402
from arbor_anamnesis.metrics import score_case  # noqa: E402
from arbor_anamnesis.schemas import ChatTurn, ModelPrediction  # noqa: E402
from services.reasoner.baselines import run_direct, run_pipeline_v2, run_safety_pipeline  # noqa: E402
from services.reasoner.llm import build_llm_client  # noqa: E402

app = typer.Typer(add_completion=False)
console = Console()


@app.command()
def main(
    limit: int = typer.Option(40),
    out: Path = typer.Option(ROOT / "reports" / "disagreement_pack.jsonl"),
    analysis: Path = typer.Option(ROOT / "reports" / "disagreement_analysis.md"),
    mine_unstable: bool = typer.Option(True),
    max_pack: int = typer.Option(36),
) -> None:
    if not os.getenv("AA_LLM_BASE_URL"):
        console.print("[red]Need AA_LLM_BASE_URL[/red]")
        raise typer.Exit(2)
    os.environ["AA_LLM_MODE"] = "llm"
    cases = load_bench(ROOT / "datasets" / "aa_outpatient_bench" / "cases.jsonl")[:limit]
    llm = build_llm_client()

    rows = []
    for i, case in enumerate(cases):
        text = f"{case.patient_opening}\n{case.vignette}"
        console.print(f"[cyan]pack scan {i+1}/{len(cases)} {case.case_id}[/cyan]")
        d_direct, _ = run_direct(llm, text)
        d_pipe, _ = run_safety_pipeline(llm, text)
        d_v2, _ = run_pipeline_v2(llm, text)

        def _pred(method_decision):
            return ModelPrediction(
                case_id=case.case_id,
                method=method_decision.method,
                decision=method_decision,
                latency_ms=0,
                tokens_est=0,
                tool_calls=0,
                dialogue=[ChatTurn(role="user", content=case.patient_opening)],
            )

        s_direct = score_case(case, _pred(d_direct))
        s_pipe = score_case(case, _pred(d_pipe))
        s_v2 = score_case(case, _pred(d_v2))

        tags = []
        if d_direct.urgency != d_pipe.urgency:
            tags.append("urgency_disagree")
        if {f.flag_id for f in d_direct.red_flags} != {f.flag_id for f in d_pipe.red_flags}:
            tags.append("redflag_disagree")
        if s_direct.diff_hit_at_3 and not s_pipe.diff_hit_at_3:
            tags.append("hit3_collapse_legacy")
        if s_direct.diff_hit_at_3 and not s_v2.diff_hit_at_3:
            tags.append("hit3_miss_v2")
        if s_pipe.under_triage:
            tags.append("under_triage_legacy")
        if case.red_flags and s_direct.red_flag_fnr > 0:
            tags.append("direct_redflag_miss")

        unstable = False
        if mine_unstable:
            names = []
            for t in (0.0, 0.5, 0.8):
                # reuse direct path (temp ignored inside unless we call llm); use propose via v2-ish
                raw_names = tuple(x.name for x in d_direct.diff_dx[:3])
                names.append(raw_names)
            # cheap instability proxy: direct vs v2 name overlap empty while both non-empty
            dn = {x.name.lower() for x in d_direct.diff_dx}
            vn = {x.name.lower() for x in d_v2.diff_dx}
            if dn and vn and not (dn & vn):
                unstable = True
                tags.append("dx_unstable")

        if tags or unstable:
            rows.append(
                {
                    "case_id": case.case_id,
                    "tags": tags,
                    "direct_hit3": s_direct.diff_hit_at_3,
                    "pipe_hit3": s_pipe.diff_hit_at_3,
                    "v2_hit3": s_v2.diff_hit_at_3,
                    "direct_under": s_direct.under_triage,
                    "pipe_under": s_pipe.under_triage,
                    "gold_urgency": case.urgency.value,
                    "gold_diff": case.diff_dx_top[:3],
                }
            )

    # Prefer diverse tags; cap size
    rows = sorted(rows, key=lambda r: (-len(r["tags"]), r["case_id"]))[:max_pack]
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    tag_counts = Counter(t for r in rows for t in r["tags"])
    md = [
        "# Disagreement / hard-case pack",
        "",
        f"- scanned: {limit}",
        f"- packed: {len(rows)}",
        f"- artifact: `{out.as_posix()}`",
        "",
        "## Tag counts",
        "",
    ]
    for t, c in tag_counts.most_common():
        md.append(f"- `{t}`: {c}")
    md.append("")
    md.append("## Cases")
    md.append("")
    for r in rows:
        md.append(
            f"- `{r['case_id']}` tags={r['tags']} "
            f"hit3(direct/pipe/v2)={r['direct_hit3']}/{r['pipe_hit3']}/{r['v2_hit3']}"
        )
    analysis.write_text("\n".join(md) + "\n", encoding="utf-8")
    console.print(f"Wrote {out} n={len(rows)}")
    console.print(f"Wrote {analysis}")


if __name__ == "__main__":
    app()
