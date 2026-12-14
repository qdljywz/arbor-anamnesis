"""
Arbor Deliberation DiffDx helpers: propose / attack / revise / vote.
Test-time only; no gold labels in scoring. Public name: Arbor Deliberation.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from arbor_anamnesis.schemas import DiffDxItem

from .llm import LLMClient, extract_json_object, heuristic_decision


def _norm_name(name: str) -> str:
    s = name.strip().lower()
    s = re.sub(r"[\s\-_/]+", "", s)
    return s


def parse_diff_list(data: Any) -> list[DiffDxItem]:
    out: list[DiffDxItem] = []
    if not isinstance(data, list):
        return out
    for i, item in enumerate(data):
        if isinstance(item, str) and item.strip():
            out.append(DiffDxItem(name=item.strip(), rationale="", rank=i + 1))
        elif isinstance(item, dict) and item.get("name"):
            out.append(
                DiffDxItem(
                    name=str(item["name"]).strip(),
                    rationale=str(item.get("rationale") or item.get("evidence") or "")[:240],
                    rank=int(item.get("rank") or i + 1),
                )
            )
    return out[:5]


def llm_propose_diff(
    llm: LLMClient,
    evidence: str,
    *,
    temperature: float = 0.2,
    n: int = 3,
    danger_dx: list[str] | None = None,
) -> list[DiffDxItem]:
    if danger_dx:
        must = "、".join(danger_dx[:5])
        system = (
            "Outpatient differential only for a RED-FLAG vignette. "
            f"You MUST prioritize these dangerous diagnoses in the top ranks when plausible: {must}. "
            "Do not replace them with vague mild labels if red-flag evidence is present. "
            'Reply JSON: {"diff_dx":[{"name":"...","rationale":"evidence-linked reason","rank":1}]} '
            f"Return exactly {n} ranked items. Not a final diagnosis; pre-consult only."
        )
    else:
        system = (
            "Outpatient differential only. Reply JSON: "
            '{"diff_dx":[{"name":"...","rationale":"evidence-linked reason","rank":1}]} '
            f"Return exactly {n} ranked items. Not a diagnosis; triage context only."
        )
    raw = llm.complete(system, evidence[-2200:], temperature=temperature)
    try:
        data = extract_json_object(raw)
        items = parse_diff_list(data.get("diff_dx"))
        if items:
            # Soft guarantee: if danger list given and none appear, prepend first danger names.
            if danger_dx:
                joined = " ".join(d.name for d in items)
                if not any(x in joined for x in danger_dx):
                    forced = [
                        DiffDxItem(name=n0, rationale="red-flag-prioritized", rank=i + 1)
                        for i, n0 in enumerate(danger_dx[:n])
                    ]
                    return forced
            return items[:n]
    except Exception:
        pass
    if danger_dx:
        return [
            DiffDxItem(name=n0, rationale="red-flag-fallback", rank=i + 1)
            for i, n0 in enumerate(danger_dx[:n])
        ]
    base = heuristic_decision(evidence, method="dx_fallback")
    return list(base.diff_dx)[:n]


def llm_attack_diff(
    llm: LLMClient, evidence: str, diff: list[DiffDxItem]
) -> dict[str, Any]:
    names = [{"name": d.name, "rationale": d.rationale, "rank": d.rank} for d in diff]
    raw = llm.complete(
        "You are a skeptical peer reviewer for outpatient pre-consult DiffDx. "
        "Find weak evidence, dangerous omissions, or contradictions with emergency red flags. "
        "Reply JSON only: "
        '{"attacks":[{"target":"dx name","issue":"..."}],'
        '"dx_supported":[true,false,true],'
        '"missing_dangerous":["..."],'
        '"score":0.0}',
        f"evidence:\n{evidence[-1800:]}\n\ndiff_dx:\n{names}",
        temperature=0.0,
    )
    try:
        return extract_json_object(raw)
    except Exception:
        return {
            "attacks": [],
            "dx_supported": [True] * len(diff),
            "missing_dangerous": [],
            "score": 0.5,
        }


def llm_revise_diff(
    llm: LLMClient,
    evidence: str,
    diff: list[DiffDxItem],
    attack: dict[str, Any],
    *,
    n: int = 3,
) -> list[DiffDxItem]:
    raw = llm.complete(
        "Revise outpatient DiffDx after peer attack. Keep safety. "
        f'Reply JSON: {{"diff_dx":[{{"name":"...","rationale":"...","rank":1}}]}} with {n} items.',
        f"evidence:\n{evidence[-1800:]}\n"
        f"prior_diff:\n{[{'name': d.name, 'rationale': d.rationale} for d in diff]}\n"
        f"attack:\n{attack}",
        temperature=0.1,
    )
    try:
        data = extract_json_object(raw)
        items = parse_diff_list(data.get("diff_dx"))
        if items:
            return items[:n]
    except Exception:
        pass
    return diff[:n]


def vote_diff_names(samples: list[list[DiffDxItem]], *, top_k: int = 3) -> list[DiffDxItem]:
    counts: Counter[str] = Counter()
    exemplars: dict[str, DiffDxItem] = {}
    for sample in samples:
        seen = set()
        for item in sample:
            key = _norm_name(item.name)
            if not key or key in seen:
                continue
            seen.add(key)
            counts[key] += 1
            if key not in exemplars:
                exemplars[key] = item
    ranked = [exemplars[k] for k, _ in counts.most_common(top_k)]
    return [
        DiffDxItem(name=item.name, rationale=item.rationale, rank=i + 1)
        for i, item in enumerate(ranked)
    ]


def jaccard_name_sets(a: list[DiffDxItem], b: list[DiffDxItem]) -> float:
    sa = {_norm_name(x.name) for x in a if x.name.strip()}
    sb = {_norm_name(x.name) for x in b if x.name.strip()}
    if not sa and not sb:
        return 1.0
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def self_consistency_score(
    llm: LLMClient, evidence: str, *, n: int = 3, seed_items: list[DiffDxItem] | None = None
) -> tuple[float, list[DiffDxItem]]:
    samples: list[list[DiffDxItem]] = []
    if seed_items:
        samples.append(seed_items)
    temps = [0.0, 0.35, 0.55][: max(0, n - len(samples))]
    for t in temps:
        samples.append(llm_propose_diff(llm, evidence, temperature=t, n=3))
    if not samples:
        return 0.0, []
    voted = vote_diff_names(samples, top_k=3)
    scores = [jaccard_name_sets(s, voted) for s in samples]
    return (sum(scores) / len(scores), voted)


def propose_attack_revise(
    llm: LLMClient, evidence: str, *, k_propose: int = 3
) -> tuple[list[DiffDxItem], dict[str, Any]]:
    samples = [
        llm_propose_diff(llm, evidence, temperature=t, n=3)
        for t in (0.0, 0.3, 0.5)[:k_propose]
    ]
    proposed = vote_diff_names(samples, top_k=3)
    attack = llm_attack_diff(llm, evidence, proposed)
    revised = llm_revise_diff(llm, evidence, proposed, attack, n=3)
    supported = attack.get("dx_supported")
    if not isinstance(supported, list):
        supported = [True] * len(revised)
    meta = {
        "sparring": True,
        "n_propose_samples": len(samples),
        "n_attacks": len(attack.get("attacks") or [])
        if isinstance(attack.get("attacks"), list)
        else 0,
        "dx_supported": supported[: len(revised)],
        "attack_score": float(attack.get("score") or 0.5),
        "missing_dangerous": attack.get("missing_dangerous") or [],
    }
    return revised, meta


def apply_cite_and_abstain(
    llm: LLMClient, evidence: str, diff: list[DiffDxItem], *, uncertainty: float
) -> tuple[list[DiffDxItem], bool, str | None, float, dict[str, Any]]:
    raw = llm.complete(
        "For each DiffDx, cite a short evidence span from the vignette. "
        "If overall differential is too uncertain, set abstain_dx=true and keep at most 2 items. "
        'JSON: {"diff_dx":[{"name":"...","rationale":"evidence: ...","rank":1}],'
        '"abstain_dx":false,"uncertainty":0.0}',
        f"evidence:\n{evidence[-1800:]}\n"
        f"diff_dx:\n{[{'name': d.name, 'rank': d.rank} for d in diff]}",
        temperature=0.0,
    )
    meta: dict[str, Any] = {"cite_evidence": True}
    try:
        data = extract_json_object(raw)
        cited = parse_diff_list(data.get("diff_dx")) or diff
        abstain = bool(data.get("abstain_dx", False))
        unc = float(data.get("uncertainty", uncertainty))
        if abstain:
            cited = cited[:2]
            meta["abstain_dx"] = True
        return (
            cited,
            abstain,
            ("differential_uncertain" if abstain else None),
            min(1.0, max(0.0, unc)),
            meta,
        )
    except Exception:
        return diff, False, None, uncertainty, meta
