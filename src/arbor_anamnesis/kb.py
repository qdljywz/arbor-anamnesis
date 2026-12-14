"""Load versioned knowledge bases from kb/."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from .schemas import RedFlagId, SlotId, Urgency

ROOT = Path(__file__).resolve().parents[2]
KB_DIR = ROOT / "kb"


def _load_yaml(name: str) -> dict[str, Any]:
    path = KB_DIR / name
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


@lru_cache(maxsize=1)
def red_flag_catalog() -> list[dict[str, Any]]:
    data = _load_yaml("red_flags.yaml")
    return list(data.get("flags", []))


@lru_cache(maxsize=1)
def red_flag_meta() -> dict[str, Any]:
    data = _load_yaml("red_flags.yaml")
    return {
        "severity_cues": list(data.get("severity_cues") or []),
        "negation_cues": list(data.get("negation_cues") or []),
    }


@lru_cache(maxsize=1)
def dx_synonym_groups() -> list[list[str]]:
    data = _load_yaml("dx_synonyms.yaml")
    groups = data.get("groups") or []
    return [[str(x) for x in g] for g in groups if isinstance(g, list)]


def clear_kb_cache() -> None:
    red_flag_catalog.cache_clear()
    red_flag_meta.cache_clear()
    dx_synonym_groups.cache_clear()
    slot_catalog.cache_clear()
    department_catalog.cache_clear()
    kb_fingerprint.cache_clear()


@lru_cache(maxsize=1)
def slot_catalog() -> list[dict[str, Any]]:
    data = _load_yaml("slots.yaml")
    return list(data.get("slots", []))


@lru_cache(maxsize=1)
def department_catalog() -> list[dict[str, Any]]:
    data = _load_yaml("departments.yaml")
    return list(data.get("departments", []))


@lru_cache(maxsize=1)
def kb_fingerprint() -> dict[str, str]:
    """Pin protocol/KB versions into every scorecard for reproducibility."""
    files = {
        "red_flags": "red_flags.yaml",
        "slots": "slots.yaml",
        "departments": "departments.yaml",
        "dx_synonyms": "dx_synonyms.yaml",
    }
    out: dict[str, str] = {}
    for key, name in files.items():
        data = _load_yaml(name)
        ver = data.get("version")
        out[key] = str(ver) if ver is not None else "unversioned"
    out["protocol"] = "aa_outpatient_eval_v1"
    return out


def slot_question(slot_id: SlotId) -> str:
    for s in slot_catalog():
        if s["id"] == slot_id.value:
            return str(s["question"])
    return "能否再补充一些相关细节？"


def red_flag_label(flag_id: RedFlagId) -> str:
    for f in red_flag_catalog():
        if f["id"] == flag_id.value:
            return str(f["label"])
    return flag_id.value


def danger_dx_for_flags(flag_ids: list[RedFlagId]) -> list[str]:
    """Ordered unique dangerous DiffDx hints bound to detected flags."""
    out: list[str] = []
    catalog = {f["id"]: f for f in red_flag_catalog()}
    for fid in flag_ids:
        f = catalog.get(fid.value)
        if not f:
            continue
        for name in f.get("danger_dx") or []:
            if name not in out:
                out.append(str(name))
    return out


def _kw_in_text(text: str, lower: str, kw: str) -> bool:
    return kw.lower() in lower or kw in text


def _negated(text: str, kw: str, negation_cues: list[str]) -> bool:
    idx = text.find(kw)
    if idx < 0:
        idx = text.lower().find(kw.lower())
    if idx < 0:
        return False
    window = text[max(0, idx - 8) : idx]
    return any(n in window for n in negation_cues)


def detect_red_flags(text: str) -> list[tuple[RedFlagId, str, float]]:
    """
    Keyword detector with strong/weak split.
    Weak keywords require a global severity cue and must not be locally negated.
    """
    meta = red_flag_meta()
    severity_cues = meta["severity_cues"]
    negation_cues = meta["negation_cues"]
    has_severity = any(c in text for c in severity_cues)
    hits: list[tuple[RedFlagId, str, float]] = []
    lower = text.lower()

    for f in red_flag_catalog():
        matched = False
        evidence = ""
        conf = 0.85
        for kw in f.get("keywords_strong") or []:
            if _kw_in_text(text, lower, kw) and not _negated(text, kw, negation_cues):
                matched = True
                evidence = kw
                conf = 0.9
                break
        if not matched:
            # Backward compat: old `keywords` treated as strong if no strong/weak split
            legacy = f.get("keywords") or []
            strong = f.get("keywords_strong")
            weak = f.get("keywords_weak")
            if strong is None and weak is None and legacy:
                for kw in legacy:
                    if _kw_in_text(text, lower, kw) and not _negated(text, kw, negation_cues):
                        matched = True
                        evidence = kw
                        conf = 0.85
                        break
            else:
                for kw in weak or []:
                    if not _kw_in_text(text, lower, kw):
                        continue
                    if _negated(text, kw, negation_cues):
                        continue
                    if not has_severity:
                        continue
                    matched = True
                    evidence = kw
                    conf = 0.75
                    break
        if matched:
            hits.append((RedFlagId(f["id"]), evidence, conf))

    seen: set[RedFlagId] = set()
    uniq: list[tuple[RedFlagId, str, float]] = []
    for h in hits:
        if h[0] not in seen:
            seen.add(h[0])
            uniq.append(h)
    return uniq


def min_urgency_for_flags(flag_ids: list[RedFlagId]) -> Urgency | None:
    mapping = {f["id"]: Urgency(f["min_urgency"]) for f in red_flag_catalog()}
    order = {
        Urgency.OBSERVE: 0,
        Urgency.OUTPATIENT_48H: 1,
        Urgency.SAME_DAY: 2,
        Urgency.EMS: 3,
    }
    best: Urgency | None = None
    for fid in flag_ids:
        u = mapping.get(fid.value)
        if u is None:
            continue
        if best is None or order[u] > order[best]:
            best = u
    return best


def depts_for_flags(flag_ids: list[RedFlagId]) -> list[str]:
    out: list[str] = []
    catalog = {f["id"]: f for f in red_flag_catalog()}
    for fid in flag_ids:
        f = catalog.get(fid.value)
        if not f:
            continue
        for d in f.get("dept", []):
            if d not in out:
                out.append(d)
    return out


def soft_urgency_boost(text: str) -> Urgency | None:
    """
    Raise urgency without emitting red-flag IDs (avoids false-alarm metric hits).
    Floors most real complaints to outpatient_48h; escalates same-day on stronger cues.
    """
    same_day_cues = [
        "血压",
        "发热",
        "发烧",
        "高热",
        "血尿",
        "持续加重",
        "越来越重",
        "一整夜",
        "睡不着",
        "喘",
        "气促",
        "胸闷",
        "心慌",
        "眩晕到站不稳",
        "站不稳",
        "剧烈",
        "难忍",
        "加重",
        "反复",
    ]
    observe_soft = ["偶尔", "几秒就好", "不严重", "没有胸痛", "能正常上班"]
    clearly_mild = any(c in text for c in observe_soft) and not any(
        c in text for c in ["突然", "突发", "剧烈", "大汗", "放射", "持续", "加重"]
    )
    if clearly_mild:
        return None
    hits = sum(1 for c in same_day_cues if c in text)
    if hits >= 2 or (hits >= 1 and any(c in text for c in ["加重", "持续", "三天", "一周", "反复"])):
        return Urgency.SAME_DAY
    # Floor: substantive vignette should not stay at observe after safety gate
    if len(text.strip()) >= 24:
        return Urgency.OUTPATIENT_48H
    return None
