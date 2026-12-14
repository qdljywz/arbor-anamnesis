"""
Arbor Deliberation for medical MCQ / short clinical answers.

Test-time multi-trace reasoning with peer verification:
  propose → verify/revise → aggregate

Uses the same OpenAI-compatible backend as baselines (e.g. local Qwen).
"""

from __future__ import annotations

import re
import time
from typing import Any

from .llm import LLMClient, extract_json_object


def _extract_choice(text: str, options: dict[str, str] | None = None) -> str | None:
    text = text.strip()
    try:
        data = extract_json_object(text)
        for k in ("answer", "choice", "final_answer", "option"):
            if k in data and data[k] is not None:
                ans = str(data[k]).strip().upper()
                m = re.search(r"[A-E]", ans)
                if m:
                    return m.group(0)
    except Exception:
        pass
    for pat in [
        r"答案[:：是为]\s*([A-E])",
        r"选择[:：]\s*([A-E])",
        r"final[_ ]?answer[:：\s]*([A-E])",
        r"\b([A-E])\b\s*$",
    ]:
        m = re.search(pat, text, flags=re.IGNORECASE | re.MULTILINE)
        if m:
            return m.group(1).upper()
    ms = re.findall(r"\b([A-E])\b", text.upper())
    if ms:
        return ms[-1]
    return None


class MedicalDeliberationMCQ:
    """Inference-time multi-trace deliberation for medical MCQs."""

    def __init__(
        self,
        llm: LLMClient,
        *,
        rollouts: int = 4,
        seed: int = 42,
    ) -> None:
        self.llm = llm
        self.rollouts = rollouts
        self.seed = seed

    def answer(
        self,
        question: str,
        options: dict[str, str],
        *,
        exam_meta: str = "",
    ) -> tuple[str | None, dict[str, Any]]:
        t0 = time.perf_counter()
        opt_text = "\n".join(f"{k}. {v}" for k, v in options.items())
        stem = f"{exam_meta}\n问题：{question}\n选项：\n{opt_text}".strip()

        candidates: list[dict[str, Any]] = []
        for i in range(self.rollouts):
            think = self.llm.complete(
                "You are a careful medical exam assistant. "
                "Think step by step briefly, then output ONLY JSON "
                '{"answer":"A|B|C|D|E","rationale":"..."} .',
                stem,
                temperature=0.3 if i else 0.0,
            )
            choice = _extract_choice(think, options)
            verify_raw = self.llm.complete(
                "Verify the candidate answer for a medical MCQ. "
                "Return ONLY JSON {\"agree\":true|false,\"answer\":\"A|B|C|D|E\",\"reason\":\"...\"}. "
                "If disagree, give your corrected answer.",
                f"{stem}\n\nCandidate solution:\n{think}\nProposed choice: {choice}",
                temperature=0.0,
            )
            agree = False
            verified = choice
            try:
                v = extract_json_object(verify_raw)
                agree = bool(v.get("agree", False))
                if v.get("answer"):
                    verified = str(v["answer"]).strip().upper()[:1]
            except Exception:
                agree = False

            score = 0.0
            if verified:
                score += 1.0
            if agree and verified == choice:
                score += 0.5
            candidates.append(
                {
                    "rollout": i,
                    "choice": verified or choice,
                    "agree": agree,
                    "score": score,
                    "raw_think": think[:500],
                }
            )

        agreed = [c for c in candidates if c["agree"] and c["choice"]]
        pool = agreed or [c for c in candidates if c["choice"]]
        final = None
        if pool:
            counts: dict[str, float] = {}
            for c in pool:
                counts[c["choice"]] = counts.get(c["choice"], 0) + 1 + 0.1 * c["score"]
            final = max(counts, key=counts.get)

        stats = {
            "latency_ms": (time.perf_counter() - t0) * 1000,
            "rollouts": self.rollouts,
            "candidates": candidates,
            "n_agreed": len(agreed),
            "method": "qwen_deliberate_mcq",
        }
        return final, stats


def answer_direct_mcq(
    llm: LLMClient, question: str, options: dict[str, str], *, exam_meta: str = ""
) -> tuple[str | None, dict[str, Any]]:
    t0 = time.perf_counter()
    opt_text = "\n".join(f"{k}. {v}" for k, v in options.items())
    stem = f"{exam_meta}\n问题：{question}\n选项：\n{opt_text}".strip()
    raw = llm.complete(
        "Answer the medical MCQ. Output ONLY JSON {\"answer\":\"A|B|C|D|E\"}.",
        stem,
        temperature=0.0,
    )
    return _extract_choice(raw, options), {
        "latency_ms": (time.perf_counter() - t0) * 1000,
        "method": "qwen_direct_mcq",
        "raw": raw[:500],
    }
