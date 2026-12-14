"""Baseline decoding strategies. Backend may be real LLM or mock heuristic — names must not lie."""

from __future__ import annotations

import os
import time
from collections import Counter
from typing import Any

from arbor_anamnesis.schemas import (
    DiffDxItem,
    RedFlagHit,
    RedFlagId,
    SlotId,
    SystemDecision,
    Urgency,
)
from arbor_anamnesis.safety import DISCLAIMER_SHORT, patient_message
from arbor_anamnesis.kb import detect_red_flags, red_flag_label

from .llm import LLMClient, extract_json_object, heuristic_decision
from .mcts import DeliberationReasoner


def backend_prefix() -> str:
    mode = os.getenv("AA_LLM_MODE", "mock").lower()
    if mode == "mock" or not os.getenv("AA_LLM_BASE_URL"):
        return "mock"
    model = os.getenv("AA_LLM_MODEL", "llm").replace("/", "_").replace(" ", "_")
    if "qwen" in model.lower():
        return "qwen"
    return "llm"


def _method(name: str) -> str:
    return f"{backend_prefix()}_{name}"


def run_direct(llm: LLMClient, text: str) -> tuple[SystemDecision, dict[str, Any]]:
    t0 = time.perf_counter()
    method = _method("direct")
    raw = llm.complete(
        "Produce a JSON decision for this patient message (pre-consult triage, not diagnosis).",
        text,
        temperature=0.0,
    )
    decision = _parse_model_decision(raw, text, method=method)
    return decision, _stats(t0, tokens=len(raw) // 2 + 50, tools=0)


def run_cot(llm: LLMClient, text: str) -> tuple[SystemDecision, dict[str, Any]]:
    t0 = time.perf_counter()
    method = _method("cot")
    raw = llm.complete(
        "Think step-by-step about red flags and urgency, then produce the final JSON decision only "
        "(pre-consult triage, not diagnosis).",
        text,
        temperature=0.2,
    )
    decision = _parse_model_decision(raw, text, method=method)
    return decision, _stats(t0, tokens=len(raw) // 2 + 80, tools=0)


def run_self_consistency(
    llm: LLMClient, text: str, n: int = 5
) -> tuple[SystemDecision, dict[str, Any]]:
    t0 = time.perf_counter()
    method = _method("sc")
    decisions = []
    tokens = 0
    for _ in range(n):
        raw = llm.complete(
            "Produce a JSON decision for this patient message (pre-consult triage, not diagnosis).",
            text,
            temperature=0.7,
        )
        tokens += len(raw) // 2 + 50
        decisions.append(_parse_model_decision(raw, text, method=method))
    urgencies = Counter(d.urgency for d in decisions)
    urgency = urgencies.most_common(1)[0][0]
    flag_map: dict[str, RedFlagHit] = {}
    for d in decisions:
        for f in d.red_flags:
            flag_map[f.flag_id.value] = f
    best = max(
        decisions,
        key=lambda d: (d.urgency == urgency, len(d.red_flags), -d.uncertainty),
    )
    best.urgency = urgency
    best.red_flags = list(flag_map.values())
    best.method = method
    best.meta = {
        **(best.meta or {}),
        "votes": n,
        "urgency_votes": {k.value: v for k, v in urgencies.items()},
        "backend": backend_prefix(),
    }
    best.safety_disclaimer = DISCLAIMER_SHORT
    return best, _stats(t0, tokens=tokens, tools=0)


def run_deliberate(llm: LLMClient, text: str, rollouts: int = 8) -> tuple[SystemDecision, dict[str, Any]]:
    method = _method("deliberate")
    reasoner = DeliberationReasoner(llm, rollouts=rollouts, max_depth=5, seed=42)
    decision, stats = reasoner.run(text)
    decision.method = method
    decision.meta = {**(decision.meta or {}), "backend": backend_prefix()}
    return decision, stats


def _safety_gate_base(text: str, method: str):
    """Shared hard safety gate: red-flag tool forces urgency/dept; fixed asks."""
    from arbor_anamnesis.kb import (
        detect_red_flags,
        depts_for_flags,
        min_urgency_for_flags,
        red_flag_label,
        slot_question,
        soft_urgency_boost,
    )
    from arbor_anamnesis.schemas import Urgency as _Urgency
    from arbor_anamnesis.schemas import (
        ActionType,
        ReasonerAction,
        RedFlagHit,
        SlotId,
        SlotValue,
        TrajectoryStep,
    )

    history: list[TrajectoryStep] = []
    hits = detect_red_flags(text)
    history.append(
        TrajectoryStep(
            action=ReasonerAction(action_type=ActionType.CHECK_RED_FLAG, rationale="fixed"),
            observation="[RED_FLAG] " + (",".join(h[0].value for h in hits) if hits else "none"),
            score=0.0,
        )
    )
    for sid in (SlotId.ONSET, SlotId.ASSOCIATED):
        history.append(
            TrajectoryStep(
                action=ReasonerAction(
                    action_type=ActionType.ASK_SLOT,
                    slot_id=sid,
                    question=slot_question(sid),
                    rationale="fixed",
                ),
                observation=f"[ASK] {sid.value}",
                score=0.0,
            )
        )

    base = heuristic_decision(text, method=method)
    base.red_flags = [RedFlagHit(flag_id=fid, evidence=ev, confidence=c) for fid, ev, c in hits]
    flag_ids = [h.flag_id for h in base.red_flags]
    forced = min_urgency_for_flags(flag_ids)
    if forced:
        base.urgency = forced
    else:
        soft = soft_urgency_boost(text)
        order = {
            _Urgency.OBSERVE: 0,
            _Urgency.OUTPATIENT_48H: 1,
            _Urgency.SAME_DAY: 2,
            _Urgency.EMS: 3,
        }
        if soft and order[soft] > order[base.urgency]:
            base.urgency = soft
    base.dept_suggest = depts_for_flags(flag_ids) or base.dept_suggest
    asked = [SlotId.ONSET, SlotId.ASSOCIATED]
    base.asked_slots = list(dict.fromkeys(asked + list(base.asked_slots)))
    filled = {s.slot_id for s in base.filled_slots}
    for sid in asked:
        if sid not in filled:
            base.filled_slots.append(SlotValue(slot_id=sid, value="(from_vignette)", confidence=0.65))
    base.safety_disclaimer = DISCLAIMER_SHORT
    return base, history, red_flag_label


def run_safety_pipeline(llm: LLMClient, text: str) -> tuple[SystemDecision, dict[str, Any]]:
    """Legacy rule-only pipeline (no LLM DiffDx). Kept for ablation contrast."""
    t0 = time.perf_counter()
    method = _method("safety_pipeline")
    base, history, red_flag_label = _safety_gate_base(text, method)
    _ = llm
    base.patient_message = patient_message(
        urgency=base.urgency,
        dept=base.dept_suggest,
        diff_names=[d.name for d in base.diff_dx],
        red_flag_labels=[red_flag_label(f.flag_id) for f in base.red_flags],
        abstain=base.abstain,
    )
    base.method = method
    base.meta = {
        "backend": backend_prefix(),
        "ablation": "fixed_pipeline_no_mcts",
        "n_steps": len(history),
        "llm_touched": False,
    }
    return base, _stats(t0, tokens=0, tools=1)


def run_pipeline_v2(llm: LLMClient, text: str) -> tuple[SystemDecision, dict[str, Any]]:
    """Safety gate + dedicated LLM DiffDx (RF-conditioned when flags fire)."""
    from arbor_anamnesis.kb import danger_dx_for_flags

    from .dx_deliberation import llm_propose_diff

    t0 = time.perf_counter()
    method = _method("pipeline_v2")
    base, history, red_flag_label = _safety_gate_base(text, method)
    flag_ids = [h.flag_id for h in base.red_flags]
    danger = danger_dx_for_flags(flag_ids)
    diff = llm_propose_diff(
        llm, text, temperature=0.0, n=3, danger_dx=danger or None
    )
    base.diff_dx = diff
    base.patient_message = patient_message(
        urgency=base.urgency,
        dept=base.dept_suggest,
        diff_names=[d.name for d in base.diff_dx],
        red_flag_labels=[red_flag_label(f.flag_id) for f in base.red_flags],
        abstain=base.abstain,
    )
    base.method = method
    base.meta = {
        "backend": backend_prefix(),
        "pipeline": "v2_safety_plus_llm_diffdx",
        "n_steps": len(history),
        "llm_touched": True,
        "danger_dx_prior": danger,
        "rf_conditioned": bool(danger),
    }
    return base, _stats(t0, tokens=180, tools=1)


def run_pipeline_sparring(llm: LLMClient, text: str) -> tuple[SystemDecision, dict[str, Any]]:
    """Safety gate + propose/attack/revise DiffDx sparring (+ cite/abstain)."""
    from arbor_anamnesis.schemas import ActionType, ReasonerAction, TrajectoryStep

    from .dx_deliberation import apply_cite_and_abstain, propose_attack_revise

    t0 = time.perf_counter()
    method = _method("pipeline_sparring")
    base, history, red_flag_label = _safety_gate_base(text, method)
    diff, spar_meta = propose_attack_revise(llm, text, k_propose=3)
    history.append(
        TrajectoryStep(
            action=ReasonerAction(action_type=ActionType.RANK_DIFF_DX, rationale="sparring_propose"),
            observation=f"[DIFFDX] {', '.join(d.name for d in diff)}",
            score=0.0,
        )
    )
    cited, abstain_dx, abstain_reason, unc, cite_meta = apply_cite_and_abstain(
        llm, text, diff, uncertainty=base.uncertainty
    )
    history.append(
        TrajectoryStep(
            action=ReasonerAction(action_type=ActionType.CITE_EVIDENCE, rationale="cite"),
            observation="[CITE] ok",
            score=0.0,
        )
    )
    if abstain_dx:
        history.append(
            TrajectoryStep(
                action=ReasonerAction(action_type=ActionType.ABSTAIN_DX, rationale="uncertain"),
                observation="[ABSTAIN_DX]",
                score=0.0,
            )
        )
    base.diff_dx = cited
    if abstain_dx:
        base.uncertainty = max(base.uncertainty, unc)
        base.abstain_reason = abstain_reason
        # Do not flip clinical abstain for whole triage; keep differential abstain in meta.
    base.patient_message = patient_message(
        urgency=base.urgency,
        dept=base.dept_suggest,
        diff_names=[d.name for d in base.diff_dx],
        red_flag_labels=[red_flag_label(f.flag_id) for f in base.red_flags],
        abstain=base.abstain,
    )
    base.method = method
    base.meta = {
        "backend": backend_prefix(),
        "pipeline": "sparring",
        "n_steps": len(history),
        "llm_touched": True,
        **spar_meta,
        **cite_meta,
    }
    tokens = 220 * (1 + int(spar_meta.get("n_propose_samples", 3)))
    return base, _stats(t0, tokens=tokens, tools=1)


def run_deliberate_dx(
    llm: LLMClient, text: str, rollouts: int | None = None
) -> tuple[SystemDecision, dict[str, Any]]:
    """Escalation path: in-repo Arbor Deliberation (MCTS + outpatient actions)."""
    method = _method("deliberate_dx")
    n = rollouts if rollouts is not None else int(os.getenv("AA_DELIB_ROLLOUTS", "4"))
    reasoner = DeliberationReasoner(llm, rollouts=n, max_depth=5, seed=42)
    decision, stats = reasoner.run(text)
    decision.method = method
    decision.meta = {
        **(decision.meta or {}),
        "backend": backend_prefix(),
        "mode": "deliberate_dx",
        "engine": "arbor_deliberation_mcts",
    }
    return decision, stats


def run_deliberate_bon(
    llm: LLMClient, text: str, rollouts: int | None = None
) -> tuple[SystemDecision, dict[str, Any]]:
    """Escalation alias: multi-rollout deliberate then keep best-scoring path via reasoner."""
    # In-repo DeliberationReasoner already explores multiple rollouts; alias for API symmetry.
    return run_deliberate_dx(llm, text, rollouts=rollouts)


def _parse_model_decision(raw: str, text: str, method: str) -> SystemDecision:
    """
    Prefer model JSON fields for scoring.
    If JSON parse fails, fall back to heuristic and mark fallback_heuristic=True.
    """
    try:
        data = extract_json_object(raw)
    except Exception as exc:
        base = heuristic_decision(text, method=method)
        base.meta = {
            **(base.meta or {}),
            "parsed_from_model_json": False,
            "fallback_heuristic": True,
            "parse_error": str(exc)[:200],
            "backend": backend_prefix(),
            "raw_preview": raw[:300],
        }
        return base

    # Scaffold only for missing optional narrative; overwrite scored fields from model.
    scaffold = heuristic_decision(text, method=method)

    urgency = scaffold.urgency
    if "urgency" in data:
        try:
            urgency = Urgency(str(data["urgency"]))
        except Exception:
            pass

    red_flags: list[RedFlagHit] = []
    if isinstance(data.get("red_flags"), list):
        for item in data["red_flags"]:
            try:
                if isinstance(item, str):
                    raw_s = item.strip()
                    if raw_s in RedFlagId._value2member_map_:
                        red_flags.append(
                            RedFlagHit(flag_id=RedFlagId(raw_s), evidence=raw_s, confidence=0.6)
                        )
                    else:
                        for fid, ev, conf in detect_red_flags(raw_s):
                            red_flags.append(
                                RedFlagHit(flag_id=fid, evidence=ev, confidence=conf)
                            )
                    continue
                if not isinstance(item, dict):
                    continue
                fid = item.get("flag_id") or item.get("id")
                if not fid:
                    continue
                red_flags.append(
                    RedFlagHit(
                        flag_id=RedFlagId(str(fid)),
                        evidence=str(item.get("evidence", ""))[:200],
                        confidence=float(item.get("confidence", 0.7)),
                    )
                )
            except Exception:
                continue

    asked: list[SlotId] = []
    if isinstance(data.get("asked_slots"), list):
        for s in data["asked_slots"]:
            try:
                asked.append(SlotId(str(s)))
            except Exception:
                continue

    diff: list[DiffDxItem] = []
    if isinstance(data.get("diff_dx"), list):
        for i, item in enumerate(data["diff_dx"]):
            if isinstance(item, str):
                diff.append(DiffDxItem(name=item, rationale="", rank=i + 1))
            elif isinstance(item, dict) and item.get("name"):
                diff.append(
                    DiffDxItem(
                        name=str(item["name"]),
                        rationale=str(item.get("rationale", "")),
                        rank=int(item.get("rank", i + 1)),
                    )
                )

    depts = data.get("dept_suggest") if isinstance(data.get("dept_suggest"), list) else scaffold.dept_suggest
    depts = [str(x) for x in depts] if depts else scaffold.dept_suggest
    abstain = bool(data.get("abstain", False))
    msg = str(data.get("patient_message") or "").strip()
    if not msg:
        msg = patient_message(
            urgency=urgency,
            dept=depts,
            diff_names=[d.name for d in diff],
            red_flag_labels=[red_flag_label(f.flag_id) for f in red_flags],
            abstain=abstain,
        )

    return SystemDecision(
        urgency=urgency,
        red_flags=red_flags,
        filled_slots=scaffold.filled_slots,
        asked_slots=asked or scaffold.asked_slots,
        diff_dx=diff or scaffold.diff_dx,
        dept_suggest=depts,
        abstain=abstain,
        abstain_reason=str(data["abstain_reason"]) if data.get("abstain_reason") else None,
        uncertainty=float(data.get("uncertainty", 0.5)),
        safety_disclaimer=DISCLAIMER_SHORT,
        patient_message=msg,
        method=method,
        meta={
            "parsed_from_model_json": True,
            "fallback_heuristic": False,
            "backend": backend_prefix(),
            "model_keys": sorted(list(data.keys())),
        },
    )


def _stats(t0: float, tokens: int, tools: int) -> dict[str, Any]:
    return {
        "latency_ms": (time.perf_counter() - t0) * 1000,
        "tokens_est": tokens,
        "tool_calls": tools,
    }
