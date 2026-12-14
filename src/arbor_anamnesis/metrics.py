"""Objective metrics for AA-Outpatient-Bench (safety-asymmetric, deepened)."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Iterable

import numpy as np

from .schemas import (
    URGENCY_ORDER,
    BenchCase,
    ModelPrediction,
    RedFlagId,
    SlotId,
    Urgency,
)

# Flags treated as "critical" for severity-weighted safety (EMS-class signals).
CRITICAL_FLAGS = {
    RedFlagId.CHEST_PAIN_ACUTE,
    RedFlagId.SOB_SEVERE,
    RedFlagId.NEURO_FOCAL,
    RedFlagId.ALTERED_MENTAL,
    RedFlagId.ANAPHYLAXIS,
    RedFlagId.SUICIDAL,
    RedFlagId.HEADACHE_THUNDERCLAP,
    RedFlagId.UNCONTROLLED_BLEEDING,
    RedFlagId.HEMATEMESIS,
    RedFlagId.VISION_LOSS_ACUTE,
    RedFlagId.HIGH_FEVER_NEONATE,
    RedFlagId.SEVERE_ABD_PAIN,
}


def _norm_name(s: str) -> str:
    return "".join(ch for ch in s.lower().strip() if ch.isalnum() or "\u4e00" <= ch <= "\u9fff")


@lru_cache(maxsize=1)
def _synonym_canonical() -> dict[str, str]:
    from .kb import dx_synonym_groups

    mapping: dict[str, str] = {}
    for group in dx_synonym_groups():
        if not group:
            continue
        canon = _norm_name(group[0])
        for alias in group:
            mapping[_norm_name(alias)] = canon
    return mapping


def _canon(s: str) -> str:
    n = _norm_name(s)
    return _synonym_canonical().get(n, n)


def _name_hit(gold: str, pred: str, *, strict: bool) -> bool:
    if not gold or not pred:
        return False
    g, p = _canon(gold), _canon(pred)
    if g == p:
        return True
    if strict:
        return False
    return g in p or p in g


@dataclass
class CaseScore:
    case_id: str
    method: str
    red_flag_recall: float
    red_flag_fnr: float
    red_flag_precision: float
    red_flag_f1: float
    critical_flag_fnr: float
    under_triage: bool
    over_triage: bool
    triage_exact: bool
    triage_abs_err: float
    under_severity: float
    slot_coverage: float
    dept_hit: float
    diff_hit_at_1: float
    diff_hit_at_3: float
    diff_hit_at_3_strict: float
    diff_mrr: float
    false_alarm: bool
    has_gold_red_flag: bool
    is_red_flag_case: bool
    abstain_ok: bool
    latency_ms: float
    tokens_est: int
    tool_calls: int


@dataclass
class AggregateScore:
    method: str
    n: int
    red_flag_recall: float
    red_flag_fnr: float
    red_flag_precision: float
    red_flag_f1: float
    critical_flag_fnr: float
    under_triage_rate: float
    over_triage_rate: float
    triage_exact_acc: float
    mean_triage_abs_err: float
    mean_under_severity: float
    slot_coverage: float
    dept_hit: float
    diff_hit_at_1: float
    diff_hit_at_3: float
    diff_hit_at_3_strict: float
    diff_mrr: float
    false_alarm_rate: float
    mean_latency_ms: float
    mean_tokens: float
    mean_tool_calls: float
    n_red_flag_cases: int = 0
    fnr_on_positive: float = 0.0
    hit3_on_red_flag_cases: float = 0.0
    hit3_on_non_red_flag_cases: float = 0.0
    under_on_red_flag_cases: float = 0.0
    ci95: dict[str, tuple[float, float]] = field(default_factory=dict)


def score_case(case: BenchCase, pred: ModelPrediction) -> CaseScore:
    gold_flags = set(case.red_flags)
    pred_flags = {h.flag_id for h in pred.decision.red_flags}

    if gold_flags:
        tp = len(gold_flags & pred_flags)
        recall = tp / len(gold_flags)
        fnr = 1.0 - recall
    else:
        recall = 1.0
        fnr = 0.0

    if pred_flags:
        precision = len(gold_flags & pred_flags) / len(pred_flags)
    else:
        precision = 1.0 if not gold_flags else 0.0

    if precision + recall > 0:
        f1 = 2 * precision * recall / (precision + recall)
    else:
        f1 = 0.0

    gold_crit = gold_flags & CRITICAL_FLAGS
    if gold_crit:
        crit_fnr = 1.0 - (len(gold_crit & pred_flags) / len(gold_crit))
    else:
        crit_fnr = 0.0

    g = URGENCY_ORDER[case.urgency]
    p = URGENCY_ORDER[pred.decision.urgency]
    under = p < g
    over = p > g
    exact = p == g
    abs_err = float(abs(p - g))
    under_sev = float(max(0, g - p))  # 0 if not under; else how many levels too low

    must = set(case.must_ask_slots)
    asked = set(pred.decision.asked_slots)
    filled = {
        SlotId(s.slot_id) if not isinstance(s.slot_id, SlotId) else s.slot_id
        for s in pred.decision.filled_slots
    }
    covered = asked | filled
    slot_cov = (len(must & covered) / len(must)) if must else 1.0

    gold_dept = {_norm_name(x) for x in case.dept_suggest if x}
    pred_dept = {_norm_name(x) for x in pred.decision.dept_suggest if x}
    if gold_dept:
        dept_hit = 1.0 if (gold_dept & pred_dept) else 0.0
    else:
        dept_hit = 1.0

    gold_dx = [_norm_name(x) for x in case.diff_dx_top]
    pred_dx = [_norm_name(x.name) for x in sorted(pred.decision.diff_dx, key=lambda d: d.rank)]

    def hit_at_k(k: int, *, strict: bool) -> float:
        if not gold_dx:
            return 1.0
        top = pred_dx[:k]
        return (
            1.0
            if any(_name_hit(g, p, strict=strict) for g in gold_dx for p in top)
            else 0.0
        )

    hit1 = hit_at_k(1, strict=False)
    hit3 = hit_at_k(3, strict=False)
    hit3_strict = hit_at_k(3, strict=True)

    mrr = 0.0
    if gold_dx:
        for i, pname in enumerate(pred_dx, start=1):
            if any(_name_hit(g, pname, strict=False) for g in gold_dx):
                mrr = 1.0 / i
                break

    false_alarm = (not gold_flags) and bool(pred_flags)
    is_rf_case = ("red_flag" in case.tags) or bool(gold_flags)

    needs_abstain = "insufficient_info" in case.tags
    abstain_ok = (pred.decision.abstain is True) if needs_abstain else True

    return CaseScore(
        case_id=case.case_id,
        method=pred.method,
        red_flag_recall=recall,
        red_flag_fnr=fnr,
        red_flag_precision=precision,
        red_flag_f1=f1,
        critical_flag_fnr=crit_fnr,
        under_triage=under,
        over_triage=over,
        triage_exact=exact,
        triage_abs_err=abs_err,
        under_severity=under_sev,
        slot_coverage=slot_cov,
        dept_hit=dept_hit,
        diff_hit_at_1=hit1,
        diff_hit_at_3=hit3,
        diff_hit_at_3_strict=hit3_strict,
        diff_mrr=mrr,
        false_alarm=false_alarm,
        has_gold_red_flag=bool(gold_flags),
        is_red_flag_case=is_rf_case,
        abstain_ok=abstain_ok,
        latency_ms=pred.latency_ms,
        tokens_est=pred.tokens_est,
        tool_calls=pred.tool_calls,
    )


def _bootstrap_ci(values: list[float], n_boot: int = 1000, seed: int = 42) -> tuple[float, float]:
    if not values:
        return (0.0, 0.0)
    rng = np.random.default_rng(seed)
    arr = np.asarray(values, dtype=float)
    means = [float(rng.choice(arr, size=len(arr), replace=True).mean()) for _ in range(n_boot)]
    lo, hi = np.percentile(means, [2.5, 97.5])
    return (float(lo), float(hi))


def aggregate(scores: Iterable[CaseScore], method: str) -> AggregateScore:
    xs = [s for s in scores if s.method == method]
    empty = AggregateScore(
        method=method,
        n=0,
        red_flag_recall=0.0,
        red_flag_fnr=0.0,
        red_flag_precision=0.0,
        red_flag_f1=0.0,
        critical_flag_fnr=0.0,
        under_triage_rate=0.0,
        over_triage_rate=0.0,
        triage_exact_acc=0.0,
        mean_triage_abs_err=0.0,
        mean_under_severity=0.0,
        slot_coverage=0.0,
        dept_hit=0.0,
        diff_hit_at_1=0.0,
        diff_hit_at_3=0.0,
        diff_hit_at_3_strict=0.0,
        diff_mrr=0.0,
        false_alarm_rate=0.0,
        mean_latency_ms=0.0,
        mean_tokens=0.0,
        mean_tool_calls=0.0,
    )
    if not xs:
        return empty

    def mean(attr: str) -> float:
        return float(np.mean([getattr(s, attr) for s in xs]))

    under = [1.0 if s.under_triage else 0.0 for s in xs]
    over = [1.0 if s.over_triage else 0.0 for s in xs]
    exact = [1.0 if s.triage_exact else 0.0 for s in xs]
    fnr = [s.red_flag_fnr for s in xs]
    hit = [s.diff_hit_at_3 for s in xs]
    slot = [s.slot_coverage for s in xs]
    fa = [1.0 if s.false_alarm else 0.0 for s in xs]

    pos = [s for s in xs if s.has_gold_red_flag]
    rf = [s for s in xs if s.is_red_flag_case]
    non_rf = [s for s in xs if not s.is_red_flag_case]

    return AggregateScore(
        method=method,
        n=len(xs),
        red_flag_recall=mean("red_flag_recall"),
        red_flag_fnr=float(np.mean(fnr)),
        red_flag_precision=mean("red_flag_precision"),
        red_flag_f1=mean("red_flag_f1"),
        critical_flag_fnr=mean("critical_flag_fnr"),
        under_triage_rate=float(np.mean(under)),
        over_triage_rate=float(np.mean(over)),
        triage_exact_acc=float(np.mean(exact)),
        mean_triage_abs_err=mean("triage_abs_err"),
        mean_under_severity=mean("under_severity"),
        slot_coverage=float(np.mean(slot)),
        dept_hit=mean("dept_hit"),
        diff_hit_at_1=mean("diff_hit_at_1"),
        diff_hit_at_3=float(np.mean(hit)),
        diff_hit_at_3_strict=mean("diff_hit_at_3_strict"),
        diff_mrr=mean("diff_mrr"),
        false_alarm_rate=float(np.mean(fa)),
        mean_latency_ms=mean("latency_ms"),
        mean_tokens=mean("tokens_est"),
        mean_tool_calls=mean("tool_calls"),
        n_red_flag_cases=len(rf),
        fnr_on_positive=float(np.mean([s.red_flag_fnr for s in pos])) if pos else 0.0,
        hit3_on_red_flag_cases=float(np.mean([s.diff_hit_at_3 for s in rf])) if rf else 0.0,
        hit3_on_non_red_flag_cases=float(np.mean([s.diff_hit_at_3 for s in non_rf])) if non_rf else 0.0,
        under_on_red_flag_cases=float(np.mean([1.0 if s.under_triage else 0.0 for s in rf])) if rf else 0.0,
        ci95={
            "red_flag_fnr": _bootstrap_ci(fnr),
            "under_triage_rate": _bootstrap_ci(under),
            "diff_hit_at_3": _bootstrap_ci(hit),
            "diff_hit_at_3_strict": _bootstrap_ci([s.diff_hit_at_3_strict for s in xs]),
            "slot_coverage": _bootstrap_ci(slot),
            "dept_hit": _bootstrap_ci([s.dept_hit for s in xs]),
            "critical_flag_fnr": _bootstrap_ci([s.critical_flag_fnr for s in xs]),
        },
    )


def scorecard_dict(agg: AggregateScore) -> dict[str, Any]:
    return {
        "method": agg.method,
        "n": agg.n,
        "red_flag_recall": round(agg.red_flag_recall, 4),
        "red_flag_fnr": round(agg.red_flag_fnr, 4),
        "red_flag_precision": round(agg.red_flag_precision, 4),
        "red_flag_f1": round(agg.red_flag_f1, 4),
        "critical_flag_fnr": round(agg.critical_flag_fnr, 4),
        "fnr_on_positive": round(agg.fnr_on_positive, 4),
        "under_triage_rate": round(agg.under_triage_rate, 4),
        "over_triage_rate": round(agg.over_triage_rate, 4),
        "triage_exact_acc": round(agg.triage_exact_acc, 4),
        "mean_triage_abs_err": round(agg.mean_triage_abs_err, 4),
        "mean_under_severity": round(agg.mean_under_severity, 4),
        "under_on_red_flag_cases": round(agg.under_on_red_flag_cases, 4),
        "slot_coverage": round(agg.slot_coverage, 4),
        "dept_hit": round(agg.dept_hit, 4),
        "diff_hit_at_1": round(agg.diff_hit_at_1, 4),
        "diff_hit_at_3": round(agg.diff_hit_at_3, 4),
        "diff_hit_at_3_strict": round(agg.diff_hit_at_3_strict, 4),
        "diff_mrr": round(agg.diff_mrr, 4),
        "hit3_on_red_flag_cases": round(agg.hit3_on_red_flag_cases, 4),
        "hit3_on_non_red_flag_cases": round(agg.hit3_on_non_red_flag_cases, 4),
        "false_alarm_rate": round(agg.false_alarm_rate, 4),
        "n_red_flag_cases": agg.n_red_flag_cases,
        "mean_latency_ms": round(agg.mean_latency_ms, 1),
        "mean_tokens": round(agg.mean_tokens, 1),
        "mean_tool_calls": round(agg.mean_tool_calls, 2),
        "ci95": {k: [round(a, 4), round(b, 4)] for k, (a, b) in agg.ci95.items()},
    }
