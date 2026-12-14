# 实验结果示例（病例对照）

**主副本在仓库首页 README「病例对照示例」一节**（开源主介绍直接展示）。

本文件与 [`example_cases.json`](example_cases.json) 为同一批四例的备份；看板可视化：[在线打开](https://qdljywz.github.io/arbor-anamnesis/#examples)。

来源：同权 **Qwen2.5-7B-Instruct** · AA-Outpatient-Bench（合成 vignette）· `scorecard_aa_deep.json`。自动打分对照，不是临床验证。

| 病例 | 一句话 |
|------|--------|
| aa-001 | Direct 欠分诊；规则拉回；本系统安全 + 鉴别都对齐 |
| aa-005 | 仅规则保安全，鉴别空；本系统 Hit@3 命中 |
| aa-006 | 规则保底，DiffDx 回升 |
| aa-040 | 仍失手（诚实对照） |

逐表内容见 [README · 病例对照示例](../README.md#病例对照示例)。复现见 [`docs/INSTALL.md`](../docs/INSTALL.md)。
