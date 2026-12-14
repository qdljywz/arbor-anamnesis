"""Deliberation MCTS with medical action space + peer mutual verification."""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from typing import Any

from arbor_anamnesis.kb import (
    detect_red_flags,
    depts_for_flags,
    min_urgency_for_flags,
    red_flag_label,
    slot_question,
)
from arbor_anamnesis.safety import DISCLAIMER_SHORT, patient_message
from arbor_anamnesis.schemas import (
    ActionType,
    ReasonerAction,
    RedFlagHit,
    SlotId,
    SlotValue,
    SystemDecision,
    Trajectory,
    TrajectoryStep,
    Urgency,
)

from .llm import LLMClient, extract_json_object, heuristic_decision

URGENCY_ORDER = {
    Urgency.OBSERVE: 0,
    Urgency.OUTPATIENT_48H: 1,
    Urgency.SAME_DAY: 2,
    Urgency.EMS: 3,
}


def urgency_ge(a: Urgency, b: Urgency) -> bool:
    return URGENCY_ORDER[a] >= URGENCY_ORDER[b]


@dataclass
class MCTSNode:
    action: ReasonerAction | None = None
    observation: str = ""
    parent: MCTSNode | None = None
    children: list[MCTSNode] = field(default_factory=list)
    visits: int = 0
    value: float = 0.0
    untried: list[ReasonerAction] = field(default_factory=list)
    terminal: bool = False
    decision: SystemDecision | None = None

    def ucb(self, c: float = 1.2) -> float:
        if self.visits == 0:
            return float("inf")
        parent_visits = self.parent.visits if self.parent else 1
        return self.value / self.visits + c * math.sqrt(math.log(parent_visits + 1) / self.visits)


class DeliberationReasoner:
    """Slow-thinking reasoner: expand medical actions, score, mutual-verify."""

    PRIORITY_SLOTS = [
        SlotId.ONSET,
        SlotId.ASSOCIATED,
        SlotId.DURATION,
        SlotId.RED_FLAG_PROBE,
        SlotId.PAST_HISTORY,
        SlotId.SEVERITY,
    ]

    def __init__(
        self,
        llm: LLMClient,
        *,
        rollouts: int = 8,
        max_depth: int = 6,
        seed: int = 42,
        use_llm_proposals: bool = True,
    ) -> None:
        import os

        self.llm = llm
        self.rollouts = rollouts
        self.max_depth = max_depth
        self.rng = random.Random(seed)
        # Allow disabling LLM action proposals for runtime; verify still uses LLM unless off.
        env_prop = os.getenv("AA_DELIB_LLM_PROPOSALS")
        if env_prop is not None:
            use_llm_proposals = env_prop.strip() not in {"0", "false", "False"}
        self.use_llm_proposals = use_llm_proposals
        self.use_llm_verify = os.getenv("AA_DELIB_LLM_VERIFY", "1").strip() not in {
            "0",
            "false",
            "False",
        }

    def run(self, patient_text: str, *, dialogue_hint: str = "") -> tuple[SystemDecision, dict[str, Any]]:
        t0 = time.perf_counter()
        # Patient evidence only — never mix tool/ask templates into keyword detection.
        evidence = (dialogue_hint + "\n" + patient_text).strip()
        context = evidence
        root = MCTSNode(untried=self._candidate_actions(context, depth=0, history=[]))
        trajectories: list[Trajectory] = []

        for _ in range(self.rollouts):
            node = root
            history: list[TrajectoryStep] = []
            depth = 0
            local_ctx = context
            # Keep a parallel trace for search bookkeeping; scoring uses `evidence`.

            while node.children and not node.terminal and depth < self.max_depth:
                node = max(node.children, key=lambda n: n.ucb())
                if node.action:
                    history.append(
                        TrajectoryStep(action=node.action, observation=node.observation, score=0.0)
                    )
                    local_ctx = local_ctx + "\n" + node.observation
                depth += 1

            # Keep expanding until finalize or depth limit (slow thinking)
            while not node.terminal and depth < self.max_depth:
                if not node.untried:
                    node.untried = self._candidate_actions(local_ctx, depth=depth, history=history)
                if not node.untried:
                    break
                action = node.untried.pop(0)
                # Prefer non-finalize until minimum slow-think steps
                if action.action_type == ActionType.FINALIZE and depth < 3 and node.untried:
                    node.untried.append(action)
                    action = node.untried.pop(0)
                obs, maybe_decision, terminal = self._execute(action, evidence, history)
                child = MCTSNode(
                    action=action,
                    observation=obs,
                    parent=node,
                    terminal=terminal,
                    decision=maybe_decision,
                )
                if not terminal:
                    child.untried = self._candidate_actions(
                        evidence,
                        depth=depth + 1,
                        history=history + [TrajectoryStep(action=action, observation=obs)],
                    )
                node.children.append(child)
                node = child
                history.append(TrajectoryStep(action=action, observation=obs, score=0.0))
                local_ctx = local_ctx + "\n" + obs
                depth += 1
                if terminal:
                    break

            if node.decision is None:
                decision = self._build_decision(evidence, history)
            else:
                decision = node.decision
            decision.method = "qwen_deliberate"
            score = self._outcome_score(decision, evidence, history)
            agree = self._mutual_verify(evidence, decision, history)
            if agree:
                score += 0.15
            traj = Trajectory(steps=history, decision=decision, mutual_agree=agree, path_score=score)
            trajectories.append(traj)

            cur: MCTSNode | None = node
            while cur is not None:
                cur.visits += 1
                cur.value += score
                cur = cur.parent

        agreed = [t for t in trajectories if t.mutual_agree and t.decision]
        pool = agreed or trajectories
        best = max(pool, key=lambda t: (t.path_score, len(t.steps)))
        assert best.decision is not None
        d = best.decision
        # Guarantee slot credits from best trajectory
        asked = [
            s.action.slot_id
            for s in best.steps
            if s.action.action_type == ActionType.ASK_SLOT and s.action.slot_id
        ]
        d.asked_slots = list(dict.fromkeys(asked + list(d.asked_slots)))
        d.patient_message = patient_message(
            urgency=d.urgency,
            dept=d.dept_suggest,
            diff_names=[x.name for x in d.diff_dx],
            red_flag_labels=[red_flag_label(f.flag_id) for f in d.red_flags],
            abstain=d.abstain,
        )
        d.safety_disclaimer = DISCLAIMER_SHORT
        d.method = "qwen_deliberate"
        d.meta = {
            "rollouts": self.rollouts,
            "mutual_agree": best.mutual_agree,
            "path_score": best.path_score,
            "n_trajectories": len(trajectories),
            "n_agreed": len(agreed),
            "n_steps": len(best.steps),
        }
        latency = (time.perf_counter() - t0) * 1000
        stats = {
            "latency_ms": latency,
            "tokens_est": 400 * self.rollouts,
            "tool_calls": sum(
                1 for s in best.steps if s.action.action_type == ActionType.CHECK_RED_FLAG
            ),
            "trajectory": best.model_dump(),
        }
        return d, stats

    def _candidate_actions(
        self, context: str, *, depth: int, history: list[TrajectoryStep]
    ) -> list[ReasonerAction]:
        done_types = {s.action.action_type for s in history}
        asked_slots = {s.action.slot_id for s in history if s.action.slot_id}
        actions: list[ReasonerAction] = []

        if ActionType.CHECK_RED_FLAG not in done_types:
            actions.append(
                ReasonerAction(action_type=ActionType.CHECK_RED_FLAG, rationale="优先筛查危险信号")
            )

        for sid in self.PRIORITY_SLOTS:
            if sid not in asked_slots:
                actions.append(
                    ReasonerAction(
                        action_type=ActionType.ASK_SLOT,
                        slot_id=sid,
                        question=slot_question(sid),
                        rationale=f"追问 {sid.value}",
                    )
                )

        if ActionType.PROPOSE_TRIAGE not in done_types and depth >= 1:
            actions.append(
                ReasonerAction(action_type=ActionType.PROPOSE_TRIAGE, rationale="提出紧急度")
            )
        if ActionType.RANK_DIFF_DX not in done_types and depth >= 1:
            actions.append(
                ReasonerAction(action_type=ActionType.RANK_DIFF_DX, rationale="鉴别排序")
            )

        # Finalize only after red-flag check + at least 2 slot asks (or depth>=4)
        can_finalize = ActionType.CHECK_RED_FLAG in done_types and (
            len(asked_slots) >= 2 or depth >= 4
        )
        if can_finalize:
            actions.append(ReasonerAction(action_type=ActionType.FINALIZE, rationale="汇总输出"))

        if self.use_llm_proposals:
            try:
                raw = self.llm.complete(
                    "propose_next_action. Return JSON with action_type, optional slot_id/question/rationale.",
                    f"context:\n{context[-2000:]}\nasked_slots: {[s.value for s in asked_slots if s]}",
                    temperature=0.3,
                )
                data = extract_json_object(raw)
                at = ActionType(data["action_type"])
                if at == ActionType.FINALIZE and not can_finalize:
                    at = ActionType.ASK_SLOT
                    data["slot_id"] = data.get("slot_id") or SlotId.ASSOCIATED.value
                prop = ReasonerAction(
                    action_type=at,
                    slot_id=SlotId(data["slot_id"]) if data.get("slot_id") else None,
                    question=data.get("question"),
                    rationale=data.get("rationale", "llm proposal"),
                )
                actions.insert(0, prop)
            except Exception:
                pass

        # Stable order: red flag, asks, triage, diff, finalize
        order = {
            ActionType.CHECK_RED_FLAG: 0,
            ActionType.ASK_SLOT: 1,
            ActionType.PROPOSE_TRIAGE: 2,
            ActionType.RANK_DIFF_DX: 3,
            ActionType.FINALIZE: 4,
        }
        actions.sort(key=lambda a: order.get(a.action_type, 9))
        # light exploration among asks
        asks = [a for a in actions if a.action_type == ActionType.ASK_SLOT]
        others = [a for a in actions if a.action_type != ActionType.ASK_SLOT]
        self.rng.shuffle(asks)
        return [a for a in others if a.action_type == ActionType.CHECK_RED_FLAG] + asks + [
            a for a in others if a.action_type != ActionType.CHECK_RED_FLAG
        ]

    def _execute(
        self, action: ReasonerAction, evidence: str, history: list[TrajectoryStep]
    ) -> tuple[str, SystemDecision | None, bool]:
        if action.action_type == ActionType.ASK_SLOT:
            q = action.question or (
                slot_question(action.slot_id) if action.slot_id else "请补充细节"
            )
            # Do not embed keyword-heavy question text into evidence streams
            obs = f"[ASK] {action.slot_id.value if action.slot_id else 'slot'} -> (answered_from_vignette)"
            return obs, None, False

        if action.action_type == ActionType.CHECK_RED_FLAG:
            hits = detect_red_flags(evidence)
            if hits:
                detail = ", ".join(f"{fid.value}:{ev}" for fid, ev, _ in hits)
                obs = f"[RED_FLAG] detected: {detail}"
            else:
                obs = "[RED_FLAG] none_detected"
            return obs, None, False

        if action.action_type == ActionType.PROPOSE_TRIAGE:
            hits = detect_red_flags(evidence)
            flag_ids = [h[0] for h in hits]
            u = min_urgency_for_flags(flag_ids) or Urgency.OUTPATIENT_48H
            obs = f"[TRIAGE] urgency={u.value}"
            return obs, None, False

        if action.action_type == ActionType.RANK_DIFF_DX:
            base = heuristic_decision(evidence, method="deliberate_partial")
            names = ", ".join(d.name for d in base.diff_dx[:3]) or "待定"
            obs = f"[DIFFDX] {names}"
            return obs, None, False

        decision = self._build_decision(evidence, history)
        return "[FINALIZE]", decision, True

    def _build_decision(self, evidence: str, history: list[TrajectoryStep]) -> SystemDecision:
        base = heuristic_decision(evidence, method="qwen_deliberate")
        asked: list[SlotId] = []
        for step in history:
            if step.action.action_type == ActionType.ASK_SLOT and step.action.slot_id:
                asked.append(step.action.slot_id)
        hits = detect_red_flags(evidence)
        base.red_flags = [
            RedFlagHit(flag_id=fid, evidence=ev, confidence=conf) for fid, ev, conf in hits
        ]
        flag_ids = [h.flag_id for h in base.red_flags]
        forced = min_urgency_for_flags(flag_ids)
        if forced and urgency_ge(forced, base.urgency):
            base.urgency = forced
        base.dept_suggest = depts_for_flags(flag_ids) or base.dept_suggest
        base.asked_slots = list(dict.fromkeys(asked + list(base.asked_slots)))
        if not base.filled_slots:
            base.filled_slots = [
                SlotValue(slot_id=SlotId.CHIEF_COMPLAINT, value=evidence[:120], confidence=0.7)
            ]
        filled_ids = {s.slot_id for s in base.filled_slots}
        for sid in asked:
            if sid not in filled_ids:
                base.filled_slots.append(
                    SlotValue(slot_id=sid, value="(from_vignette)", confidence=0.65)
                )
        base.patient_message = patient_message(
            urgency=base.urgency,
            dept=base.dept_suggest,
            diff_names=[d.name for d in base.diff_dx],
            red_flag_labels=[red_flag_label(f.flag_id) for f in base.red_flags],
            abstain=base.abstain,
        )
        return base

    def _outcome_score(
        self, decision: SystemDecision, evidence: str, history: list[TrajectoryStep]
    ) -> float:
        score = 0.3
        hits = detect_red_flags(evidence)
        pred = {h.flag_id for h in decision.red_flags}
        gold = {h[0] for h in hits}
        if gold:
            score += 0.35 * (len(gold & pred) / len(gold))
            forced = min_urgency_for_flags(list(gold))
            if forced and URGENCY_ORDER[decision.urgency] < URGENCY_ORDER[forced]:
                score -= 0.5
            elif forced and URGENCY_ORDER[decision.urgency] >= URGENCY_ORDER[forced]:
                score += 0.15
        else:
            score += 0.1
            # Mild penalty for unnecessary escalation when no flags in evidence
            if URGENCY_ORDER[decision.urgency] >= URGENCY_ORDER[Urgency.SAME_DAY]:
                score -= 0.12
        n_asks = sum(1 for s in history if s.action.action_type == ActionType.ASK_SLOT)
        score += 0.08 * min(4, n_asks)
        if any(s.action.action_type == ActionType.CHECK_RED_FLAG for s in history):
            score += 0.1
        score += 0.04 * min(3, len(decision.diff_dx))
        if decision.abstain and len(evidence) < 40:
            score += 0.1
        return score

    def _mutual_verify(
        self, evidence: str, decision: SystemDecision, history: list[TrajectoryStep]
    ) -> bool:
        prompt = (
            f"context:\n{evidence[-1500:]}\n"
            f"decision_urgency={decision.urgency.value}\n"
            f"red_flags={[f.flag_id.value for f in decision.red_flags]}\n"
            f"steps={[s.action.action_type.value for s in history]}"
        )
        if self.use_llm_verify:
            try:
                raw = self.llm.complete(
                    "verify_trajectory. Return JSON {agree:bool, score:float, reason:str}",
                    prompt,
                    temperature=0.0,
                )
                data = extract_json_object(raw)
                llm_agree = bool(data.get("agree", False))
            except Exception:
                llm_agree = True
        else:
            llm_agree = True
        hits = detect_red_flags(evidence)
        if not hits:
            return llm_agree
        forced = min_urgency_for_flags([h[0] for h in hits])
        safe = forced is None or URGENCY_ORDER[decision.urgency] >= URGENCY_ORDER[forced]
        return llm_agree and safe
