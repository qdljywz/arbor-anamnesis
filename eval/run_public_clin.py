"""
CMB-Clin open QA: Direct vs Deliberation with automatic keyword-coverage scoring.

Gold diagnosis phrases are heuristically extracted from reference answers
(lines after 诊断： / 诊断:). This is a transparent proxy metric, not expert grading.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np
import typer
from rich.console import Console

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from services.reasoner.llm import build_llm_client  # noqa: E402

app = typer.Typer(add_completion=False)
console = Console()


def extract_gold_terms(answer: str) -> list[str]:
    terms: list[str] = []
    for m in re.finditer(r"诊断[:：]\s*([^\n。；;]+)", answer):
        chunk = m.group(1)
        for part in re.split(r"[，,、/;；]", chunk):
            p = part.strip()
            if 2 <= len(p) <= 40:
                terms.append(p)
    if not terms:
        first = answer.strip().splitlines()[0] if answer.strip() else ""
        for part in re.split(r"[，,、/;；]", first):
            p = re.sub(r"^[\d\.\,、\s]+", "", part.strip())
            if 2 <= len(p) <= 30:
                terms.append(p)
    seen = set()
    out = []
    for t in terms:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out[:8]


def coverage(pred: str, gold_terms: list[str]) -> float:
    if not gold_terms:
        return 0.0
    hit = sum(1 for t in gold_terms if t and t in pred)
    return hit / len(gold_terms)


def direct_answer(llm, case_text: str, question: str) -> str:
    return llm.complete(
        "你是医学案例分析助手（研究用，非诊疗）。根据病例回答问题，给出诊断名称与简要依据。",
        f"病例：\n{case_text}\n\n问题：{question}\n请用中文回答。",
        temperature=0.0,
    )


def deliberate_answer(llm, case_text: str, question: str, rollouts: int = 3) -> str:
    drafts = []
    for i in range(rollouts):
        draft = llm.complete(
            "逐步分析病例（研究用）。先列关键阳性发现，再给出诊断草案。",
            f"病例：\n{case_text}\n\n问题：{question}",
            temperature=0.2 if i else 0.0,
        )
        verify = llm.complete(
            "作为核对者：检查诊断是否与病例证据一致。输出修订后的最终中文回答（可同意原稿）。",
            f"病例：\n{case_text}\n问题：{question}\n草案：\n{draft}",
            temperature=0.0,
        )
        drafts.append(verify)
    return max(drafts, key=lambda x: len(x))


@app.command()
def main(
    data: Path = typer.Option(ROOT / "datasets" / "public" / "cmb" / "cmb_clin_test.jsonl"),
    limit: int = typer.Option(20),
    rollouts: int = typer.Option(2),
    out: Path = typer.Option(ROOT / "reports" / "scorecard_cmb_clin_qwen.json"),
) -> None:
    if not os.getenv("AA_LLM_BASE_URL"):
        raise typer.Exit("Need AA_LLM_BASE_URL")
    os.environ["AA_LLM_MODE"] = "llm"
    llm = build_llm_client()

    rows = []
    with data.open(encoding="utf-8") as f:
        for line in f:
            rows.append(json.loads(line))
            if len(rows) >= limit:
                break

    d_scores, r_scores = [], []
    details = []
    for i, row in enumerate(rows):
        case = row.get("description", "")
        qas = row.get("QA_pairs") or []
        qa = None
        for item in qas:
            if "诊断" in item.get("question", ""):
                qa = item
                break
        if qa is None and qas:
            qa = qas[0]
        if not qa:
            continue
        gold_terms = extract_gold_terms(qa.get("answer", ""))
        t0 = time.perf_counter()
        d_pred = direct_answer(llm, case, qa["question"])
        d_cov = coverage(d_pred, gold_terms)
        r_pred = deliberate_answer(llm, case, qa["question"], rollouts=rollouts)
        r_cov = coverage(r_pred, gold_terms)
        d_scores.append(d_cov)
        r_scores.append(r_cov)
        details.append(
            {
                "id": row.get("id", i),
                "title": row.get("title"),
                "gold_terms": gold_terms,
                "direct_coverage": d_cov,
                "deliberate_coverage": r_cov,
                "direct_preview": d_pred[:200],
                "deliberate_preview": r_pred[:200],
                "latency_s": time.perf_counter() - t0,
            }
        )
        console.print(
            f"[{i+1}/{len(rows)}] direct_cov={d_cov:.2f} deliberate_cov={r_cov:.2f} terms={gold_terms[:3]}"
        )

    report = {
        "is_real_llm_run": True,
        "model": os.getenv("AA_LLM_MODEL"),
        "dataset": str(data),
        "n": len(d_scores),
        "metric": "diagnosis_keyword_coverage",
        "metric_note": "Proxy auto metric from gold answer text; not clinician grading.",
        "direct_mean_coverage": float(np.mean(d_scores)) if d_scores else 0.0,
        "deliberate_mean_coverage": float(np.mean(r_scores)) if r_scores else 0.0,
        "delta": float(np.mean(r_scores) - np.mean(d_scores)) if d_scores else 0.0,
        "details": details,
        "disclaimer": "Public-data research only. Not clinical validation.",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    console.print(
        f"direct={report['direct_mean_coverage']:.3f} "
        f"deliberate={report['deliberate_mean_coverage']:.3f} "
        f"delta={report['delta']:+.3f}"
    )
    console.print(f"Wrote {out}")


if __name__ == "__main__":
    app()
