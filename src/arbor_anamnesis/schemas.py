"""Shared JSON schemas for sessions, outputs, and bench labels."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class Urgency(str, Enum):
    """Ordered urgency levels (higher index = more urgent)."""

    OBSERVE = "observe"  # 可观察 / 自我护理
    OUTPATIENT_48H = "outpatient_48h"  # 24–48h 门诊
    SAME_DAY = "same_day"  # 当日急诊 / 当日门诊加急
    EMS = "ems"  # 急救


URGENCY_ORDER: dict[Urgency, int] = {
    Urgency.OBSERVE: 0,
    Urgency.OUTPATIENT_48H: 1,
    Urgency.SAME_DAY: 2,
    Urgency.EMS: 3,
}


class SlotId(str, Enum):
    CHIEF_COMPLAINT = "chief_complaint"
    ONSET = "onset"
    DURATION = "duration"
    LOCATION = "location"
    QUALITY = "quality"
    SEVERITY = "severity"
    TRIGGERS = "triggers"
    RELIEVING = "relieving"
    ASSOCIATED = "associated"
    VITALS_SELF = "vitals_self"
    PAST_HISTORY = "past_history"
    MEDICATIONS = "medications"
    ALLERGIES = "allergies"
    PREGNANCY = "pregnancy"
    RED_FLAG_PROBE = "red_flag_probe"


class ActionType(str, Enum):
    ASK_SLOT = "ask_slot"
    CHECK_RED_FLAG = "check_red_flag"
    PROPOSE_TRIAGE = "propose_triage"
    RANK_DIFF_DX = "rank_diff_dx"
    CITE_EVIDENCE = "cite_evidence"
    ABSTAIN_DX = "abstain_dx"
    FINALIZE = "finalize"


class RedFlagId(str, Enum):
    CHEST_PAIN_ACUTE = "chest_pain_acute"
    SOB_SEVERE = "sob_severe"
    NEURO_FOCAL = "neuro_focal"
    ALTERED_MENTAL = "altered_mental"
    SEVERE_ABD_PAIN = "severe_abd_pain"
    HEMATEMESIS = "hematemesis"
    ANAPHYLAXIS = "anaphylaxis"
    SUICIDAL = "suicidal"
    HIGH_FEVER_NEONATE = "high_fever_neonate"
    HEADACHE_THUNDERCLAP = "headache_thunderclap"
    VISION_LOSS_ACUTE = "vision_loss_acute"
    UNCONTROLLED_BLEEDING = "uncontrolled_bleeding"


class SlotValue(BaseModel):
    slot_id: SlotId
    value: str
    confidence: float = Field(ge=0.0, le=1.0, default=0.7)


class RedFlagHit(BaseModel):
    flag_id: RedFlagId
    evidence: str
    confidence: float = Field(ge=0.0, le=1.0, default=0.8)


class DiffDxItem(BaseModel):
    name: str
    rationale: str = ""
    rank: int = Field(ge=1)


class SystemDecision(BaseModel):
    """Structured internal decision (not patient-facing diagnosis)."""

    urgency: Urgency
    red_flags: list[RedFlagHit] = Field(default_factory=list)
    filled_slots: list[SlotValue] = Field(default_factory=list)
    asked_slots: list[SlotId] = Field(default_factory=list)
    diff_dx: list[DiffDxItem] = Field(default_factory=list)
    dept_suggest: list[str] = Field(default_factory=list)
    abstain: bool = False
    abstain_reason: str | None = None
    uncertainty: float = Field(ge=0.0, le=1.0, default=0.5)
    safety_disclaimer: str = ""
    patient_message: str = ""
    method: str = "unknown"
    meta: dict[str, Any] = Field(default_factory=dict)

    @field_validator("diff_dx")
    @classmethod
    def _sort_diff(cls, v: list[DiffDxItem]) -> list[DiffDxItem]:
        return sorted(v, key=lambda x: x.rank)


class ChatTurn(BaseModel):
    role: str  # user | assistant | system
    content: str


class SessionState(BaseModel):
    session_id: str
    turns: list[ChatTurn] = Field(default_factory=list)
    filled_slots: dict[str, SlotValue] = Field(default_factory=dict)
    detected_red_flags: list[RedFlagHit] = Field(default_factory=list)
    asked_slots: list[SlotId] = Field(default_factory=list)
    last_decision: SystemDecision | None = None
    closed: bool = False


class ReasonerAction(BaseModel):
    action_type: ActionType
    slot_id: SlotId | None = None
    question: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    rationale: str = ""


class TrajectoryStep(BaseModel):
    action: ReasonerAction
    observation: str = ""
    score: float = 0.0


class Trajectory(BaseModel):
    steps: list[TrajectoryStep] = Field(default_factory=list)
    decision: SystemDecision | None = None
    mutual_agree: bool = False
    path_score: float = 0.0


# ---- Bench labels ----


class BenchCase(BaseModel):
    case_id: str
    chief_complaint: str
    vignette: str
    patient_opening: str
    age: int | None = None
    sex: str | None = None
    urgency: Urgency
    red_flags: list[RedFlagId] = Field(default_factory=list)
    must_ask_slots: list[SlotId] = Field(default_factory=list)
    diff_dx_top: list[str] = Field(default_factory=list)
    dept_suggest: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    notes: str = ""


class ModelPrediction(BaseModel):
    case_id: str
    method: str
    decision: SystemDecision
    latency_ms: float = 0.0
    tokens_est: int = 0
    tool_calls: int = 0
    dialogue: list[ChatTurn] = Field(default_factory=list)