"""FastAPI orchestrator + patient-facing chat UI."""

from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from arbor_anamnesis.kb import slot_question  # noqa: E402
from arbor_anamnesis.schemas import ChatTurn, SessionState, SlotId, SystemDecision  # noqa: E402
from arbor_anamnesis.safety import DISCLAIMER_FULL  # noqa: E402
from services.reasoner.baselines import (  # noqa: E402
    run_cot,
    run_deliberate,
    run_direct,
    run_pipeline_v2,
    run_safety_pipeline,
)
from services.reasoner.llm import build_llm_client  # noqa: E402

app = FastAPI(title="Arbor Anamnesis", version="0.1.0")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
static_dir = Path(__file__).parent / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

SESSIONS: dict[str, SessionState] = {}


class ChatRequest(BaseModel):
    session_id: str | None = None
    message: str = Field(min_length=1)
    method: str = "pipeline_v2"


class ChatResponse(BaseModel):
    session_id: str
    assistant_message: str
    decision: SystemDecision | None
    disclaimer: str


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        "index.html",
        {"request": request, "disclaimer": DISCLAIMER_FULL},
    )


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "llm_mode": os.getenv("AA_LLM_MODE", "mock")}


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    sid = req.session_id or str(uuid.uuid4())
    state = SESSIONS.get(sid) or SessionState(session_id=sid)
    state.turns.append(ChatTurn(role="user", content=req.message))

    transcript = "\n".join(f"{t.role}: {t.content}" for t in state.turns)
    llm = build_llm_client()
    method = req.method.lower()
    if method in {"pipeline_v2", "arbor", "anamnesis"}:
        decision, stats = run_pipeline_v2(llm, transcript)
    elif method in {"safety_pipeline", "safety"}:
        decision, stats = run_safety_pipeline(llm, transcript)
    elif method in {"qwen_deliberate", "deliberate"}:
        decision, stats = run_deliberate(
            llm, transcript, rollouts=int(os.getenv("AA_DELIB_ROLLOUTS", "6"))
        )
    elif method in {"qwen_cot", "cot"}:
        decision, stats = run_cot(llm, transcript)
    else:
        decision, stats = run_direct(llm, transcript)

    decision.meta.update({"session_stats": stats})

    # Interactive follow-up: if no red flags and few turns, ask a slot before closing narrative
    follow = None
    if (
        not decision.red_flags
        and not decision.abstain
        and len([t for t in state.turns if t.role == "user"]) < 3
        and SlotId.ASSOCIATED not in state.asked_slots
    ):
        follow = slot_question(SlotId.ASSOCIATED)
        state.asked_slots.append(SlotId.ASSOCIATED)
        # Prefer question-forward message early in intake
        assistant = (
            f"{decision.safety_disclaimer}\n\n"
            f"我先帮您把情况问清楚（这不是诊断）。{follow}"
        )
    else:
        assistant = decision.patient_message
        state.closed = decision.urgency.value in {"ems", "same_day"} or len(state.turns) >= 8

    state.turns.append(ChatTurn(role="assistant", content=assistant))
    state.last_decision = decision
    for f in decision.red_flags:
        if f.flag_id not in {x.flag_id for x in state.detected_red_flags}:
            state.detected_red_flags.append(f)
    SESSIONS[sid] = state

    return ChatResponse(
        session_id=sid,
        assistant_message=assistant,
        decision=decision,
        disclaimer=DISCLAIMER_FULL,
    )


@app.get("/api/session/{session_id}")
def get_session(session_id: str) -> SessionState:
    if session_id not in SESSIONS:
        raise HTTPException(404, "session not found")
    return SESSIONS[session_id]