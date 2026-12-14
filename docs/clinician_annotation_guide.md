# 医生标注与抽检指南

本指南说明如何对 `AA-Outpatient-Bench` 做人工抽检与标签修订。项目范围见 [`PUBLIC_CLAIMS.md`](PUBLIC_CLAIMS.md)。

## 标注对象

文件：`datasets/aa_outpatient_bench/cases.jsonl`  
每行一个 JSON。请只改标签字段，勿改 `case_id`。

## 必标字段

| 字段 | 规则 |
|------|------|
| `urgency` | `ems` / `same_day` / `outpatient_48h` / `observe`（有序；欠分诊比过分诊更严重） |
| `red_flags` | 必须识别的危险信号 ID 列表；可空。宁可多标关键危险信号，勿漏致命信号 |
| `must_ask_slots` | 理想预问诊应覆盖的槽位 |
| `diff_dx_top` | 3–5 个「合理鉴别方向」（中文规范名），不是确诊 |
| `dept_suggest` | 可接受科室集合（可多选） |

可选：`notes` 写争议点；`tags` 保留 `red_flag` / `insufficient_info` 等。

## 抽检流程（建议）

1. **分层抽样**：危险信号病例 100% 初检；普通病例随机 ≥20%。
2. **双盲**：两位医生独立标注；不一致由第三人仲裁。
3. **一致性**：报告 urgency 加权 kappa、red_flag 集合 Jaccard。
4. **冻结**：校准后写入 `cases.clinician_v1.jsonl`，评测默认切到该文件。
5. **变更控制**：任何改标需记录日期、标注者角色（可匿名工号）、变更理由。

## 安全原则

- 产品文案必须保持「非诊断 / 非处方」。
- 危险信号与 `ems`/`same_day` 决策以保守（保护患者）为优先。
- 信息不足病例应鼓励 `abstain` 或继续追问，而不是硬给鉴别。

## 标注工作表（可复制）

```
case_id:
urgency:
red_flags:
must_ask_slots:
diff_dx_top:
dept_suggest:
annotator_id:
date:
confidence: high|medium|low
comments:
```

## 接入已校准版本

将校准文件放到：

`datasets/aa_outpatient_bench/cases.clinician_v1.jsonl`

然后：

```bash
python -m eval.run_baselines --mode mock --out reports/scorecard_clinician.json
```

（如需改默认路径，编辑 `arbor_anamnesis.bench.DEFAULT_BENCH` 或在加载时传 path。）