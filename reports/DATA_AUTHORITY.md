# 测试数据权威性说明

> 实验设计：[`docs/experiment_design_validity.md`](../docs/experiment_design_validity.md)。  
> 使用范围：[`docs/PUBLIC_CLAIMS.md`](../docs/PUBLIC_CLAIMS.md)。

## 当前主评测集：AA-Outpatient-Bench

| 维度 | 现状 | 说明 |
|------|------|------|
| 来源 | `generate_seed.py`：40 精标种子 + 确定性扩写至 200 | 研究自建基准 |
| 金标准 | 作者写入的 `urgency` / `red_flags` / `diff_dx_top` / `must_ask_slots` | 可复现、可自动打分 |
| 与真实病历 | 非真实患者数据 | 无隐私风险；分布代表性另议 |
| 程序审计 | `reports/AA_SEED_AUDIT.md`（AA-40） | 含工具漏检类问题记录（如 `aa-001`） |
| 同义词 | `kb/dx_synonyms.yaml` | 降低 DiffDx 措辞噪声 |

**用途：** 同权策略对照、消融与工程回归。

## 本轮已做

1. 种子审计：`eval/audit_aa_seed.py` → `AA_SEED_AUDIT.md`
2. 同义词表进入 Hit 匹配归一
3. DDXPlus validate_2k 冒烟：`DDXPLUS_EXTRAPOLATION.md`（STCC/CMB 本机下载未纳入）

## 可继续加强

- 医生双人标注 + kappa
- 脱敏真实预问诊前瞻结局
