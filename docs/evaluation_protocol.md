# AA-Outpatient-Bench 评测协议

> 设计有效性与「是否行业通用」总述：[`experiment_design_validity.md`](experiment_design_validity.md)。

## 目标

在**同一真实模型权重**上比较解码策略（不是换模型）：

| 策略 | 说明 |
|------|------|
| `direct` | 单次结构化输出 |
| `cot` | 显式链式思考后输出 |
| `sc` | Self-Consistency（多数投票） |
| `deliberate` | Arbor Deliberation：MCTS + 医疗动作空间 + 同伴互验 |

`mode=mock` 只用关键词启发式冒烟，方法名会记为 `mock_*`，**禁止**写成 Qwen 结果。

## 数据

- 主集：`datasets/aa_outpatient_bench/cases.jsonl`
- 每例标签：`urgency`、`red_flags`、`must_ask_slots`、`diff_dx_top`、`dept_suggest`
- 范围：[`docs/PUBLIC_CLAIMS.md`](PUBLIC_CLAIMS.md)

## 主指标（安全非对称）

### 核心（验收）

1. **Red-flag FNR**（越低越好）— 核心安全  
2. **Under-triage rate**（越低越好）— 欠分诊  
3. **DiffDx Hit@3** — 鉴别可用性  

### 加深层（报告宜同时给出）

4. Red-flag Precision / F1、**Critical-flag FNR**、阳性子集 FNR  
5. Over-triage、**triage absolute error**、**under-severity**（欠了几档）  
6. DiffDx Hit@1、**Hit@3 strict**（禁止子串模糊）、MRR  
7. **Dept hit**、Slot coverage、无金标红旗时的 false-alarm rate  
8. 分层：红旗病例 vs 非红旗病例的 Hit@3 / 欠分诊  
9. 延迟 / token / 工具调用 — 性价比  

报告须含 **bootstrap 95% CI**，禁止只报裸准确率。  
数据权威性见 `reports/DATA_AUTHORITY.md`。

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
python -m eval.run_baselines --mode llm --out reports/scorecard_qwen.json
```

固定：`seed=42`；Deliberation rollouts 默认 8（`AA_DELIB_ROLLOUTS`）。  
只有报告里 `is_real_llm_run: true` 才能称为「与 Qwen 对照」。

## 验收（首期，仅针对真实同权对照）

相对同一模型的 `*_direct`：

- `*_deliberate` 的 red-flag FNR **不升高且宜下降**
- under-triage **不恶化**
