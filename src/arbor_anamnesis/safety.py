"""Patient-facing non-diagnostic safety copy."""

from __future__ import annotations

from .schemas import Urgency

DISCLAIMER_SHORT = (
    "本服务仅提供预问诊与就医引导，不能替代执业医师诊疗，不给出诊断或处方。"
)

DISCLAIMER_FULL = (
    "Arbor Anamnesis 是研究/原型系统，用于帮助您整理症状并提示就医紧急程度。"
    "输出不是诊断、不是处方、不是急救指令。"
    "若出现胸痛、呼吸困难、一侧肢体无力、意识改变、大出血、严重过敏等紧急情况，"
    "请立即拨打当地急救电话或前往急诊。"
)

URGENCY_PATIENT_COPY: dict[Urgency, str] = {
    Urgency.EMS: (
        "根据您描述的危险信号，建议立即拨打急救电话或前往最近的急诊科，不要等待。"
    ),
    Urgency.SAME_DAY: (
        "建议您尽快（尽量当日）前往急诊或可立即接诊的门诊就诊，并随身携带既往病历与用药清单。"
    ),
    Urgency.OUTPATIENT_48H: (
        "建议在 24–48 小时内预约相应门诊就诊；若症状加重或出现新的危险信号，请立即就医。"
    ),
    Urgency.OBSERVE: (
        "目前信息更偏向可观察/自我护理范畴，但仍建议记录症状变化；"
        "若加重、反复或出现危险信号，请及时就医。"
    ),
}

DIFF_DX_PREFIX = (
    "以下仅为「可能相关的就诊方向」供您与医生沟通时参考，不是诊断结论："
)

ABSTAIN_COPY = (
    "目前信息仍不足以做可靠的就医引导。建议继续补充关键症状细节，"
    "或直接前往附近医疗机构由医生评估。"
)


def patient_message(
    *,
    urgency: Urgency,
    dept: list[str],
    diff_names: list[str],
    red_flag_labels: list[str],
    abstain: bool = False,
    followup_question: str | None = None,
) -> str:
    parts: list[str] = [DISCLAIMER_SHORT]
    if abstain:
        parts.append(ABSTAIN_COPY)
        if followup_question:
            parts.append(f"想再确认一下：{followup_question}")
        return "\n\n".join(parts)

    if red_flag_labels:
        parts.append("识别到需警惕的信号：" + "、".join(red_flag_labels) + "。")

    parts.append(URGENCY_PATIENT_COPY[urgency])

    if dept:
        parts.append("可优先考虑的就诊科室提示：" + "、".join(dept) + "。")

    if diff_names:
        listed = "；".join(f"{i+1}. {n}" for i, n in enumerate(diff_names[:5]))
        parts.append(f"{DIFF_DX_PREFIX}\n{listed}")

    if followup_question:
        parts.append(f"为把情况问得更清楚，请问：{followup_question}")

    return "\n\n".join(parts)