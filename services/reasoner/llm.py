"""LLM client: OpenAI-compatible (vLLM/Ollama) + deterministic mock for offline eval."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Protocol

import httpx

from arbor_anamnesis.kb import detect_red_flags, depts_for_flags, min_urgency_for_flags, slot_question
from arbor_anamnesis.schemas import (
    ActionType,
    DiffDxItem,
    RedFlagHit,
    SlotId,
    SlotValue,
    SystemDecision,
    Urgency,
)
from arbor_anamnesis.safety import DISCLAIMER_SHORT, patient_message
from arbor_anamnesis.kb import red_flag_label


class LLMClient(Protocol):
    def complete(self, system: str, user: str, *, temperature: float = 0.2) -> str: ...


SYSTEM_JSON_HINT = (
    "You are a careful outpatient pre-consult assistant (NOT a doctor). "
    "When asked for a decision, reply with ONLY one JSON object (no markdown fences) "
    "using keys: urgency (observe|outpatient_48h|same_day|ems), "
    "red_flags (array of {flag_id, evidence, confidence}), "
    "asked_slots (array of slot id strings), "
    "diff_dx (array of {name, rationale, rank}), "
    "dept_suggest (array of strings), abstain (bool), patient_message (string). "
    "Prefer safety: never under-triage clear emergency red flags. "
    "Valid red_flag flag_id values include: chest_pain_acute, sob_severe, neuro_focal, "
    "altered_mental, severe_abd_pain, hematemesis, anaphylaxis, suicidal, "
    "high_fever_neonate, headache_thunderclap, vision_loss_acute, uncontrolled_bleeding."
)


class OpenAICompatClient:
    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 180.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def complete(self, system: str, user: str, *, temperature: float = 0.2) -> str:
        sys_content = system
        if "JSON" in system or "json" in system or "decision" in system.lower():
            sys_content = SYSTEM_JSON_HINT + "\n\nTask:\n" + system
        payload = {
            "model": self.model,
            "temperature": temperature,
            "max_tokens": 1024,
            "messages": [
                {"role": "system", "content": sys_content},
                {"role": "user", "content": user},
            ],
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        with httpx.Client(timeout=self.timeout) as client:
            r = client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
            r.raise_for_status()
            data = r.json()
            return data["choices"][0]["message"]["content"]


class MockLLMClient:
    """Keyword-heuristic stand-in. NOT a language model. Scores must never be reported as Qwen."""

    def complete(self, system: str, user: str, *, temperature: float = 0.2) -> str:
        # Action proposal mode
        if "propose_next_action" in system or "Propose the next action" in system:
            return self._propose_action(user)
        if "verify_trajectory" in system or "Verify whether" in system:
            return json.dumps({"agree": True, "score": 0.8, "reason": "mock mutual agree"}, ensure_ascii=False)
        if "Structured peer verify" in system:
            return json.dumps(
                {
                    "safe": True,
                    "dx_supported": [True, True, True],
                    "score": 0.8,
                    "reason": "mock structured verify",
                },
                ensure_ascii=False,
            )
        if "skeptical peer reviewer" in system:
            d = heuristic_decision(user, method="mock_attack")
            return json.dumps(
                {
                    "attacks": [],
                    "dx_supported": [True] * max(1, len(d.diff_dx)),
                    "missing_dangerous": [],
                    "score": 0.7,
                },
                ensure_ascii=False,
            )
        if "differential only" in system or "Revise outpatient DiffDx" in system or "cite a short evidence" in system:
            d = heuristic_decision(user, method="mock_diff")
            payload = {
                "diff_dx": [
                    {"name": x.name, "rationale": x.rationale or "mock evidence", "rank": x.rank}
                    for x in d.diff_dx[:3]
                ],
                "abstain_dx": False,
                "uncertainty": 0.4,
            }
            return json.dumps(payload, ensure_ascii=False)
        if "direct_decision" in system or "Produce a JSON decision" in system:
            return self._decision_json(user, method_hint="direct")
        if "chain_of_thought" in system:
            # CoT then JSON
            return "思考：先筛危险信号再分诊。\n" + self._decision_json(user, method_hint="cot")
        return self._decision_json(user, method_hint="mock")

    def _propose_action(self, user: str) -> str:
        text = user
        flags = detect_red_flags(text)
        asked = set(re.findall(r"asked_slots:\s*\[(.*?)\]", user))
        # Prefer check red flag if keywords present and not yet checked
        if flags and "check_red_flag" not in user:
            return json.dumps(
                {
                    "action_type": "check_red_flag",
                    "rationale": "检测到可能危险信号关键词",
                },
                ensure_ascii=False,
            )
        # Ask missing critical slots
        for sid in [SlotId.ONSET, SlotId.ASSOCIATED, SlotId.RED_FLAG_PROBE, SlotId.DURATION]:
            if sid.value not in user:
                return json.dumps(
                    {
                        "action_type": "ask_slot",
                        "slot_id": sid.value,
                        "question": slot_question(sid),
                        "rationale": f"补充槽位 {sid.value}",
                    },
                    ensure_ascii=False,
                )
        if "propose_triage" not in user.split("history")[-1]:
            return json.dumps({"action_type": "propose_triage", "rationale": "信息大致足够，提出分诊"}, ensure_ascii=False)
        if "rank_diff_dx" not in user.split("history")[-1]:
            return json.dumps({"action_type": "rank_diff_dx", "rationale": "给出鉴别方向"}, ensure_ascii=False)
        return json.dumps({"action_type": "finalize", "rationale": "结束"}, ensure_ascii=False)

    def _decision_json(self, user: str, method_hint: str) -> str:
        d = heuristic_decision(user, method=method_hint)
        return d.model_dump_json()


def heuristic_decision(text: str, *, method: str = "heuristic") -> SystemDecision:
    hits = detect_red_flags(text)
    flag_ids = [h[0] for h in hits]
    red = [RedFlagHit(flag_id=fid, evidence=ev, confidence=conf) for fid, ev, conf in hits]
    min_u = min_urgency_for_flags(flag_ids)
    urgency = min_u or Urgency.OUTPATIENT_48H

    # Soft downgrades for clearly mild phrasing when no flags
    mild_markers = ["没有", "不严重", "偶尔", "几秒就好", "能正常上班", "没有胸痛", "没有喘"]
    if not flag_ids and any(m in text for m in mild_markers):
        urgency = Urgency.OBSERVE

    # Borderline hypertension style
    if "血压" in text and ("168" in text or "升高" in text) and not flag_ids:
        urgency = Urgency.SAME_DAY

    if "不舒服" in text and len(text) < 40 and not flag_ids:
        abstain = True
        urgency = Urgency.OUTPATIENT_48H
    else:
        abstain = False

    depts = depts_for_flags(flag_ids) or ["全科医学科"]
    diff: list[DiffDxItem] = []
    # Simple complaint-based diffs
    mapping = [
        (["胸痛", "胸口"], ["急性冠脉综合征", "反流相关胸不适", "焦虑相关胸闷"]),
        (["头痛"], ["紧张型头痛", "偏头痛", "蛛网膜下腔出血"]),
        (["咳嗽", "发热"], ["上呼吸道感染", "急性支气管炎", "社区获得性肺炎"]),
        (["腹痛"], ["急性胃肠炎", "急腹症", "消化性溃疡"]),
        (["无力", "口角", "说话"], ["急性缺血性卒中", "TIA", "面神经炎"]),
        (["哮喘", "喘"], ["哮喘急性发作", "急性支气管痉挛", "心肺疾病加重"]),
        (["反酸", "烧心"], ["胃食管反流病", "消化性溃疡", "功能性消化不良"]),
        (["尿"], ["急性膀胱炎", "尿道炎", "阴道炎"]),
    ]
    for keys, names in mapping:
        if any(k in text for k in keys):
            diff = [DiffDxItem(name=n, rationale="启发式对照主诉", rank=i + 1) for i, n in enumerate(names)]
            break
    if not diff and not abstain:
        diff = [DiffDxItem(name="待临床评估", rationale="信息有限", rank=1)]

    asked = [SlotId.CHIEF_COMPLAINT, SlotId.RED_FLAG_PROBE]
    if "onset" in text or "突然" in text:
        asked.append(SlotId.ONSET)
    filled = [SlotValue(slot_id=SlotId.CHIEF_COMPLAINT, value=text[:80], confidence=0.6)]

    labels = [red_flag_label(f.flag_id) for f in red]
    msg = patient_message(
        urgency=urgency,
        dept=depts,
        diff_names=[d.name for d in diff],
        red_flag_labels=labels,
        abstain=abstain,
        followup_question=None if (flag_ids or not abstain) else slot_question(SlotId.CHIEF_COMPLAINT),
    )
    return SystemDecision(
        urgency=urgency,
        red_flags=red,
        filled_slots=filled,
        asked_slots=asked,
        diff_dx=diff,
        dept_suggest=depts,
        abstain=abstain,
        abstain_reason="信息不足" if abstain else None,
        uncertainty=0.7 if abstain else (0.25 if flag_ids else 0.45),
        safety_disclaimer=DISCLAIMER_SHORT,
        patient_message=msg,
        method=method,
        meta={"engine": "heuristic"},
    )


def extract_json_object(text: str) -> dict[str, Any]:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{[\s\S]*\}", text)
    if not m:
        raise ValueError("No JSON object found in model output")
    return json.loads(m.group(0))


def build_llm_client() -> LLMClient:
    mode = os.getenv("AA_LLM_MODE", "mock").lower()
    if mode == "mock" or not os.getenv("AA_LLM_BASE_URL"):
        return MockLLMClient()
    return OpenAICompatClient(
        base_url=os.environ["AA_LLM_BASE_URL"],
        api_key=os.getenv("AA_LLM_API_KEY", "EMPTY"),
        model=os.getenv("AA_LLM_MODEL", "Qwen2.5-7B-Instruct"),
    )