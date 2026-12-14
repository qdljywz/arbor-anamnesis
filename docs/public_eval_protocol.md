# 公开数据评测协议：Qwen vs Qwen+Deliberation

## 可行性结论

可用公开/合成数据完成「同题对照」闭环。范围见 [`PUBLIC_CLAIMS.md`](PUBLIC_CLAIMS.md)。开放题（如 CMB-Clin 论述）宜用可复现的自动近似指标，并与专家阅卷区分开。

---

## 实验设计（核心）

**同一模型权重**：本地 `Qwen2.5-7B-Instruct`  
**变量只有解码策略**：

| 条件 | 含义 |
|------|------|
| `qwen_direct` | 单次生成（原 Qwen） |
| `qwen_cot` | 链式思考 |
| `qwen_sc` | Self-Consistency |
| `qwen_deliberate` | Arbor Deliberation（MCTS + 同伴互验） |

同一题、同一温度/种子协议；报告 `is_real_llm_run=true`。

---

## 评测集（全部公开，无需你方素材）

| 数据集 | 任务 | 自动金标准 | 主指标 |
|--------|------|------------|--------|
| **CMB-Exam**（优先） | 中文医学选择题 | 选项字母 | Accuracy + bootstrap CI |
| **CMB-Clin** | 中文病例开放问答 | 参考答案文本 | 诊断关键词覆盖 / ROUGE-L（辅助） |
| **AA-Outpatient-Bench** | 门诊预问诊 vignette（仓库合成） | 结构化标签 | 红旗 FNR、欠分诊、Hit@3、槽位覆盖 |
| STCC / DDXPlus（补下后） | 分诊/鉴别外推 | 公开标签 | disposition / escalation |

---

## 量化指标定义

### A. 医学知识/病例（CMB-Exam）

- **Accuracy** = 正确题数 / 总题数  
- **95% bootstrap CI**  
- **配对 McNemar**：Direct vs Deliberate 是否显著不同  

### B. 门诊预问诊（AA-Bench）

- **RedFlag FNR**（越低越好，安全硬指标）  
- **Under-triage rate**（越低越好，安全硬指标）  
- **Over-triage rate**（成本）  
- **DiffDx Hit@3 / MRR**  
- **Slot coverage**  
- **Latency / tokens**（性价比）  

验收（公开研究标准）：相对 Direct，Deliberate 的 FNR↓ 且 under-triage 不升；或 CMB-Exam Accuracy↑。

### C. 诚实性字段（强制）

每份 scorecard 必须含：
- `is_real_llm_run`
- `fallback_heuristic_rate`（解析失败回退启发式的比例；过高则实验无效）
- `model` / `base_url` / `rollouts`

---

## 「优化」指什么（本项目）

**Phase 1**：推理时 Deliberation，不改权重 —— 用搜索与互验换准确率。  
**Phase 2**：公开题轨迹 + 结果正确性信号 → 可选轻量 SFT/PPM（仍不用你方私有数据）。
