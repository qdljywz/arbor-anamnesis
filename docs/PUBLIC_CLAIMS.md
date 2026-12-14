# 表述说明

## 建议怎么讲

门诊预问诊难在同时「少漏危急」和「鉴别仍有用」。**Arbor Anamnesis** 把危险信号规则和 DiffDx 分开做。主结果基于 **Qwen2.5-7B-Instruct**（[Hugging Face](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct) / [ModelScope](https://www.modelscope.cn/models/Qwen/Qwen2.5-7B-Instruct)）与 AA-Outpatient-Bench（N=40），相对 Direct：

- 危险信号漏检 FNR：0.20 → 0.00  
- 欠分诊：0.25 → 0.075  
- DiffDx Hit@3：0.575 → 0.825  
- 危险信号例 Hit@3：0.25 → 0.75  

相对只有规则的路径，FNR 仍为 0，Hit@3 从约 0.25 回到 0.83。安全主要来自危险信号规则，鉴别回升主要来自独立 DiffDx。仓库还提供评测集、版本化 KB 与 scorecard，方便改完做回归。

短句：

> 预问诊里，安全和有用经常互相挤压；Arbor Anamnesis 把危险信号规则和鉴别拆开，用同场对照说明两者可以一起变好。

引用结果时请注明：模型、N、策略 ID（默认编排为 `pipeline_v2`）、`is_real_llm_run`，以及 scorecard 中的 `kb` 版本。报告见 `reports/AA_DEEP_METRICS_REPORT.md`。

## 范围

主评测使用合成 vignette 上的自动指标；金标准按研究约定写入，便于复现，尚未做多中心医生共识校准。本仓库面向预问诊研究与产品原型，不能替代诊疗；出现危急征象时应按急救流程处理。也不宜用通用医学选择题成绩代替门诊预问诊结论。
