# 完备实验方案：Qwen vs Qwen+Deliberation（公开数据，一次跑完）

## 目标

在**同一本地权重** `Qwen2.5-7B-Instruct` 上，量化「Arbor Deliberation 慢思考外壳」相对「原 Qwen Direct」是否提升医学推理与门诊安全相关指标。全程使用公开/仓库合成数据，不依赖业务方私有素材。

## 实验设计

| 项 | 设定 |
|----|------|
| 模型 | Qwen2.5-7B-Instruct（ModelScope 本地） |
| 服务 | `http://127.0.0.1:8000/v1` |
| 自变量 | 解码策略：`direct` vs `deliberate`（rollouts=2，互验开启） |
| 控制 | 同题、同权重、同 JSON 抽取规则 |
| 随机 | Direct T=0；Deliberate 首条 T=0，后续 rollout T=0.3 |

## 评测 A：CMB-Exam-val（主实验）

- 数据：`datasets/public/cmb/cmb_exam_val.jsonl`
- 子集：仅单字母金标准（约 240 题）
- 指标：Accuracy、bootstrap 95% CI、配对翻转（Deliberate 纠错/改坏）、McNemar 近似
- 产出：`reports/scorecard_cmb_val_full_qwen.json`

## 评测 B：AA-Outpatient-Bench（业务相关）

- 数据：`datasets/aa_outpatient_bench/cases.jsonl` 前 40 精标种子（非扩写）
- 策略：`direct` vs `deliberate`（跳过 SC 以控制时长）
- 指标：红旗 FNR、欠分诊、过分诊、DiffDx Hit@3、槽位覆盖
- 产出：`reports/scorecard_qwen_seed40.json`

## 成功判据（研究口径）

1. CMB：Deliberate Accuracy ≥ Direct，且纠错 ≥ 改坏  
2. AA：相对 Direct，红旗 FNR 不升、欠分诊不升（理想双降）  
3. 报告必须含 `is_real_llm_run=true`；禁止把 mock 当 Qwen 结果  

## 完整报告

跑完后写入 `reports/FULL_EXPERIMENT_REPORT.md`。
