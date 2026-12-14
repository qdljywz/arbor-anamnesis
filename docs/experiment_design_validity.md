# 实验设计有效性说明

> 说明本仓库的对照实验能支持什么结论。范围见 [`PUBLIC_CLAIMS.md`](PUBLIC_CLAIMS.md)。  
> 配套：`reports/DATA_AUTHORITY.md`、`docs/evaluation_protocol.md`。

## 能支持什么

在同一模型权重、同一批题目、同一套自动指标下，比较不同编排策略是否带来可复现的改进。当前主结论是：相对 Direct，Arbor Anamnesis（危险信号规则 + 独立 DiffDx；策略 ID `pipeline_v2`）在危险信号 FNR、欠分诊与 DiffDx Hit@3 上同向变好；相对仅危险信号规则，FNR 持平而 Hit@3 回升。

## 对照怎么做

| 要素 | 做法 |
|------|------|
| 同模型权重 | 固定 Qwen2.5-7B-Instruct |
| 同题同协议 | 同一批 vignette、同一接口与解析规则 |
| 基线 | Direct；另保留仅危险信号规则作消融 |
| 默认系统 | Arbor Anamnesis = 危险信号规则 + 独立 DiffDx（策略 ID `pipeline_v2`） |
| 不确定性 | bootstrap 95% CI |
| 公开主表 | 只保留进入最终系统的对照条件 |

这样可以把差异主要归因于编排策略，而不是换模型或换题。

## 指标怎么读

| 指标 | 作用 |
|------|------|
| 危险信号漏检 FNR | 安全：危险信号有没有漏 |
| 欠分诊 / 过分诊 | 安全与成本 |
| DiffDx Hit@k | 鉴别是否有用 |
| 延迟 / token | 代价 |
| 本仓库具体公式与同义词匹配 | 写在协议里，便于复现 |

这些是面向预问诊编排的自动代理指标，不是医院运营 KPI，也不是统一国标。

## 数据怎么用

AA-Outpatient-Bench 是合成 vignette + 研究约定金标：任务贴合、可自动打分、便于同权对照。它适合做方法比较与工程回归；外推到真实门诊需要另做抽检与前瞻验证。细节见 `reports/DATA_AUTHORITY.md`。

## 为什么相信相对改进

1. 只改编排，不改权重。  
2. 主验收优先看 FNR 与欠分诊，同时报告 Hit@3。  
3. 用 Direct / 纯规则 / v2 同场对照，分开看安全与鉴别的贡献。  
4. 报告危险信号例分层与假阳性，避免总分掩盖子群失败。  
5. scorecard 记录 `is_real_llm_run`、模型与 `kb` 版本。

主结果见 `reports/AA_DEEP_METRICS_REPORT.md`；对外表述见 [`PUBLIC_CLAIMS.md`](PUBLIC_CLAIMS.md)。

## 还可加强

1. 医生双标子集与一致性  
2. 公开外推集单独成章  
3. 脱敏真实预问诊的小样本前瞻
