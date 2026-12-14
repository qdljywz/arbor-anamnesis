# 实验结果示例（病例对照）

首页 README 只保留通俗对照；本页是带评测 ID 的完整表，便于复现与引用。

来源：同权 **Qwen2.5-7B-Instruct** · AA-Outpatient-Bench · `scorecard_aa_deep.json`。  
机器可读：[`example_cases.json`](example_cases.json) · 看板：[在线](https://qdljywz.github.io/arbor-anamnesis/#examples)。  
自动打分，不是临床验证。紧急度档：`ems`＝急救，`same_day`＝当日，`outpatient_48h`＝48 小时门诊。

## aa-001 · 胸痛大汗

**vignette**：58岁男性，静息突发压榨性胸痛30分钟，放射左臂，大汗，轻度气促。有高血压史。

| | 紧急度 | 本例危险信号漏检 | Hit@3 | DiffDx |
|--|--------|------------------|------:|--------|
| 金标 | ems | — | — | 急性冠脉综合征 · 主动脉夹层 · 肺栓塞 |
| 单次生成（`direct`） | same_day | 是 | 中 | 急性心肌梗死 · 肺栓塞 |
| 仅危险信号规则（消融） | ems | 否 | 中 | 急性冠脉综合征 · 反流相关胸不适 · 焦虑相关胸闷 |
| Arbor Anamnesis | ems | 否 | 中 | 急性冠脉综合征 · 主动脉夹层 · 肺栓塞 |

## aa-005 · 想结束生命

**vignette**：35岁男性，主动表达自杀意念并有计划倾向。

| | 紧急度 | 本例危险信号漏检 | Hit@3 | DiffDx |
|--|--------|------------------|------:|--------|
| 金标 | ems | — | — | 重度抑郁发作 · 急性应激 · 双相情感障碍 |
| 单次生成（`direct`） | same_day | 是 | 未中 | 待临床评估 |
| 仅危险信号规则（消融） | ems | 否 | 未中 | 待临床评估 |
| Arbor Anamnesis | ems | 否 | 中 | 自杀风险 · 重度抑郁发作 · 急性应激反应 |

## aa-006 · 呕血黑便

**vignette**：55岁男性，呕血伴柏油样便，轻度头晕。既往饮酒。

| | 紧急度 | 本例危险信号漏检 | Hit@3 | DiffDx |
|--|--------|------------------|------:|--------|
| 金标 | same_day | — | — | 上消化道出血 · 消化性溃疡 · 食管静脉曲张出血 |
| 单次生成（`direct`） | same_day | 是 | 未中 | 胃溃疡出血 · 食管静脉曲张破裂出血 |
| 仅危险信号规则（消融） | same_day | 否 | 未中 | 待临床评估 |
| Arbor Anamnesis | same_day | 否 | 中 | 上消化道出血 · 消化性溃疡出血 · 食管胃底静脉曲张破裂 |

## aa-040 · 紧张性短暂胸闷（仍失手）

**vignette**：32岁女性，情境性短暂胸闷，无典型缺血症状。

| | 紧急度 | 本例危险信号漏检 | Hit@3 | DiffDx |
|--|--------|------------------|------:|--------|
| 金标 | outpatient_48h | — | — | 焦虑相关胸闷 · 肋软骨炎 · 反流相关胸不适 |
| 单次生成（`direct`） | outpatient_48h | 否 | 未中 | 焦虑或压力引起的心慌 · … |
| 仅危险信号规则（消融） | outpatient_48h | 否 | 中 | 急性冠脉综合征 · 反流相关胸不适 · 焦虑相关胸闷 |
| Arbor Anamnesis | outpatient_48h | 否 | 未中 | 焦虑或压力相关症状 · 功能性胸痛 · GERD |

## 复现

见 [`docs/INSTALL.md`](../docs/INSTALL.md) · [`docs/evaluation_protocol.md`](../docs/evaluation_protocol.md) · [`AA_DEEP_METRICS_REPORT.md`](AA_DEEP_METRICS_REPORT.md)。
