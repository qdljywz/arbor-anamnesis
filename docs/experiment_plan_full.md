# 完备实验方案：同权对照（公开 / 合成数据）

## 目标

在同一本地权重 `Qwen2.5-7B-Instruct` 上，量化默认编排 `pipeline_v2` 相对 Direct 与仅危险信号规则，在门诊预问诊代理指标上的改进。全程使用公开或仓库合成数据。

## 实验设计

| 项 | 设定 |
|----|------|
| 模型 | Qwen2.5-7B-Instruct |
| 服务 | `http://127.0.0.1:8000/v1` |
| 自变量 | `direct` / `safety_pipeline` / `pipeline_v2` |
| 控制 | 同题、同权重、同 JSON 抽取规则 |
| 可选加时 | `deliberate_*`（非默认） |

## 评测 A：AA-Outpatient-Bench（主实验）

- 数据：`datasets/aa_outpatient_bench/cases.jsonl` 前 40 精标种子  
- 策略：`direct` / `safety_pipeline` / `pipeline_v2`  
- 指标：危险信号 FNR、欠分诊、过分诊、DiffDx Hit@3、槽位覆盖、分层 Hit@3  
- 产出：`reports/scorecard_aa_deep.json`、`reports/AA_DEEP_METRICS_REPORT.md`

## 评测 B：CMB-Exam（可选外推）

- 数据：公开 CMB 选择题子集  
- 用途：同权解码/加时实验的补充，不替代门诊主结论  

## 成功判据（研究口径）

1. AA：相对 Direct，危险信号 FNR 与欠分诊下降，Hit@3 上升  
2. 相对仅危险信号规则：FNR 持平，Hit@3 回升  
3. 报告必须含 `is_real_llm_run=true`；不能把 mock 当真实模型结果  

## 完整报告

主结果写入 `reports/AA_DEEP_METRICS_REPORT.md`；看板见 `reports/experiment_dashboard.html`。
