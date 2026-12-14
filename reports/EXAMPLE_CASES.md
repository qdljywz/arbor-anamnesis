# 实验结果示例（病例对照）

来源：同权 **Qwen2.5-7B-Instruct** · AA-Outpatient-Bench（合成 vignette）· 主 scorecard `scorecard_aa_deep.json`。  
机器可读摘要：[`example_cases.json`](example_cases.json)。看板可视化：[在线打开](https://qdljywz.github.io/arbor-anamnesis/#examples)。

说明：以下为**自动打分对照示例**，不是临床验证；紧急度档位 `ems` / `same_day` / `outpatient_48h` 与评测协议一致。

## aa-001 · 危险信号漏检 → 规则拉回

**主诉 vignette**：58岁男性，静息突发压榨性胸痛30分钟，放射左臂，大汗，轻度气促。有高血压史。

| | 紧急度 | 本例危险信号漏检 | Hit@3 | DiffDx |
|--|--------|------------------|------:|--------|
| 金标 | ems | — | — | 急性冠脉综合征 · 主动脉夹层 · 肺栓塞 |
| Direct | same_day | 是 | 中 | 急性心肌梗死 · 肺栓塞 |
| 仅危险信号规则 | ems | 否 | 中 | 急性冠脉综合征 · 反流相关胸不适 · 焦虑相关胸闷 |
| Arbor Anamnesis | ems | 否 | 中 | 急性冠脉综合征 · 主动脉夹层 · 肺栓塞 |

Direct 把紧急度压低；规则抬回 `ems`。本系统在保安全的同时把鉴别对齐到金标三条。

## aa-005 · 安全与鉴别一起修好

**主诉 vignette**：35岁男性，主动表达自杀意念并有计划倾向。

| | 紧急度 | 本例危险信号漏检 | Hit@3 | DiffDx |
|--|--------|------------------|------:|--------|
| 金标 | ems | — | — | 重度抑郁发作 · 急性应激 · 双相情感障碍 |
| Direct | same_day | 是 | 未中 | 待临床评估 |
| 仅危险信号规则 | ems | 否 | 未中 | 待临床评估 |
| Arbor Anamnesis | ems | 否 | 中 | 自杀风险 · 重度抑郁发作 · 急性应激反应 |

仅规则能升紧急度，鉴别仍空；接上独立 DiffDx 后 Hit@3 命中。

## aa-006 · 规则保底，DiffDx 回升

**主诉 vignette**：55岁男性，呕血伴柏油样便，轻度头晕。既往饮酒。

| | 紧急度 | 本例危险信号漏检 | Hit@3 | DiffDx |
|--|--------|------------------|------:|--------|
| 金标 | same_day | — | — | 上消化道出血 · 消化性溃疡 · 食管静脉曲张出血 |
| Direct | same_day | 是 | 未中 | 胃溃疡出血 · 食管静脉曲张破裂出血 |
| 仅危险信号规则 | same_day | 否 | 未中 | 待临床评估 |
| Arbor Anamnesis | same_day | 否 | 中 | 上消化道出血 · 消化性溃疡出血 · 食管胃底静脉曲张破裂 |

对应主表叙事：安全主要来自危险信号规则，鉴别回升主要来自独立 DiffDx。

## aa-040 · 仍失手（诚实对照）

**主诉 vignette**：32岁女性，情境性短暂胸闷，无典型缺血症状。

| | 紧急度 | 本例危险信号漏检 | Hit@3 | DiffDx |
|--|--------|------------------|------:|--------|
| 金标 | outpatient_48h | — | — | 焦虑相关胸闷 · 肋软骨炎 · 反流相关胸不适 |
| Direct | outpatient_48h | 否 | 未中 | 焦虑或压力引起的心慌 · … |
| 仅危险信号规则 | outpatient_48h | 否 | 中 | 急性冠脉综合征 · 反流相关胸不适 · 焦虑相关胸闷 |
| Arbor Anamnesis | outpatient_48h | 否 | 未中 | 焦虑或压力相关症状 · 功能性胸痛 · GERD |

无危险信号例上紧急度正确，但本轮 Hit@3 未过同义词打分——默认编排不是每例都赢。

## 怎么自己复现

见 [`docs/INSTALL.md`](../docs/INSTALL.md) 与 [`docs/evaluation_protocol.md`](../docs/evaluation_protocol.md)。整表见 [`AA_DEEP_METRICS_REPORT.md`](AA_DEEP_METRICS_REPORT.md)。
