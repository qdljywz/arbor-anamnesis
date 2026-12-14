# AA-Outpatient-Bench 评测协议

> 设计说明见 [`experiment_design_validity.md`](experiment_design_validity.md)。

## 目标

在**同一模型权重**上比较编排策略（不是换模型）：

| 策略 | 说明 |
|------|------|
| `direct` | 单次结构化输出 |
| `safety_pipeline` | 危险信号规则为主，无独立 LLM DiffDx |
| `pipeline_v2` | 危险信号规则 + 独立 DiffDx（默认主系统） |
| `deliberate_*` | 可选测试时搜索 |

`mode=mock` 只用关键词启发式冒烟，方法名会记为 `mock_*`，不能写成真实模型结果。

## 数据

- 主集：`datasets/aa_outpatient_bench/cases.jsonl`
- 每例标签：`urgency`、`red_flags`、`must_ask_slots`、`diff_dx_top`、`dept_suggest`
- 范围：[`PUBLIC_CLAIMS.md`](PUBLIC_CLAIMS.md)

## 主指标（安全非对称）

### 核心（验收）

1. **Red-flag FNR**（越低越好）  
2. **Under-triage rate**（越低越好）  
3. **DiffDx Hit@3**  

### 加深层（报告宜同时给出）

4. Red-flag Precision / F1、Critical-flag FNR、阳性子集 FNR  
5. Over-triage、triage absolute error、under-severity  
6. DiffDx Hit@1、Hit@3 strict、MRR  
7. Dept hit、Slot coverage、无金标危险信号时的假阳性率  
8. 分层：危险信号病例 vs 非危险信号病例的 Hit@3 / 欠分诊  
9. 延迟 / token / 工具调用  

报告须含 **bootstrap 95% CI**。数据说明见 `reports/DATA_AUTHORITY.md`。

## 复现命令

```bash
# 离线 mock（无 GPU）——流水线冒烟，不是模型实验
python -m eval.run_baselines --mode mock --out reports/scorecard_mock.json

# 真实 Qwen2.5-7B-Instruct（权重请自行下载，本仓不附带）
# HF: https://huggingface.co/Qwen/Qwen2.5-7B-Instruct
# ModelScope: https://www.modelscope.cn/models/Qwen/Qwen2.5-7B-Instruct
set AA_LLM_MODE=llm
set AA_LLM_BASE_URL=http://127.0.0.1:8000/v1
set AA_LLM_API_KEY=EMPTY
set AA_LLM_MODEL=Qwen2.5-7B-Instruct
python -m eval.run_aa_innov --limit 40 --strategies direct,safety_pipeline,pipeline_v2
```

固定：`seed=42`。只有报告里 `is_real_llm_run: true` 才能称为真实模型对照。

## 验收（主系统）

相对同一模型的 `direct`：

- `pipeline_v2` 的危险信号 FNR **不升高且宜下降**
- 欠分诊 **不恶化**
- DiffDx Hit@3 **上升**

相对 `safety_pipeline`：FNR 持平或更好，Hit@3 明显回升。
