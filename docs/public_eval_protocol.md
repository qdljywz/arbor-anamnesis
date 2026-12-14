# 公开数据评测协议

## 用途

在公开或仓库合成数据上，做同权、同题的策略对照。主结论以 AA-Outpatient-Bench 上的 `pipeline_v2` 为准；Deliberation 与其它解码策略可作为可选加时实验。范围见 [`PUBLIC_CLAIMS.md`](PUBLIC_CLAIMS.md)。

## 实验设计

**同一模型权重**：`Qwen2.5-7B-Instruct`  
**主对照变量**：编排策略（危险信号规则与 DiffDx 是否解耦）

| 条件 | 含义 |
|------|------|
| `direct` | 单次结构化生成 |
| `safety_pipeline` | 危险信号规则为主，无独立 LLM DiffDx |
| `pipeline_v2` | 危险信号规则 + 独立 DiffDx（默认主系统） |
| `deliberate_*` | 可选测试时搜索 |

同一题、同一温度/种子协议；报告 `is_real_llm_run=true`。

## 评测集

| 数据集 | 任务 | 主指标 |
|--------|------|--------|
| **AA-Outpatient-Bench** | 门诊预问诊 vignette | 危险信号 FNR、欠分诊、Hit@3、槽位覆盖 |
| **CMB-Exam**（可选） | 中文医学选择题 | Accuracy + bootstrap CI |
| STCC / DDXPlus（可选） | 分诊/鉴别外推 | 单独成章，不替代主结论 |

## 门诊主指标

- **RedFlag FNR**（越低越好）  
- **Under-triage rate**（越低越好）  
- **DiffDx Hit@3 / MRR**  
- **Slot coverage**  
- **Latency / tokens**

验收：相对 Direct，`pipeline_v2` 的 FNR 与欠分诊不升且宜下降，Hit@3 上升；相对仅危险信号规则，FNR 持平而 Hit@3 回升。

## 诚实性字段

每份 scorecard 应含：

- `is_real_llm_run`
- `fallback_heuristic_rate`
- `model` / `base_url`
- `kb` 版本指纹
