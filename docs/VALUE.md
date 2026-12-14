# 价值与实验结果

## 价值落在哪

预问诊系统推不动，很少是因为「话不够多」，更多是两类结果让人无法信任：

- 危险情况没拦住  
- 或者拦得很紧，但鉴别几乎没有信息量  

Arbor Anamnesis 的贡献，是把这两类失败拆开治理，并证明默认流水线可以同时改善，而不必被迫二选一：

| 你真正要的 | 本仓库对应什么 |
|------------|----------------|
| 少漏危急、少欠分诊 | 版本化危险信号规则 + 紧急度规则；实验里 FNR、欠分诊相对 Direct 下降 |
| 鉴别仍然有用 | 危险信号规则后独立 DiffDx；相对纯规则，Hit@3 从约 0.25 回到 0.83 |
| 改完知道有没有倒退 | AA-Outpatient-Bench + 门诊向指标 + KB/协议指纹 |
| 不把延迟当默认代价 | 主路径是流水线；Deliberation 按难例保留 |

一句话：先把「安全」和「有用」做成可分开验收的两层，再交给同权实验决定默认开哪一层、要不要加时。

## 基座模型

主实验固定使用 **Qwen2.5-7B-Instruct**。权重不随仓分发，下载地址：

- Hugging Face：https://huggingface.co/Qwen/Qwen2.5-7B-Instruct  
- ModelScope：https://www.modelscope.cn/models/Qwen/Qwen2.5-7B-Instruct  

## 主表（Qwen2.5-7B-Instruct · AA-40 · red_flags 0.2.0）

相对 Direct：

| | Direct | Arbor Anamnesis |
|--|-------:|----------------:|
| 危险信号 FNR | 0.200 | 0.000 |
| 欠分诊 | 0.250 | 0.075 |
| Hit@3 | 0.575 | 0.825 |
| 危险信号例 Hit@3 | 0.250 | 0.750 |

相对仅危险信号规则：FNR 同为 0，Hit@3 从 0.25 升到 0.825。假阳性约 2.5%。

读法：危险信号规则解释安全收益；独立 DiffDx 解释鉴别回升。完整表见 [AA_DEEP_METRICS_REPORT.md](../reports/AA_DEEP_METRICS_REPORT.md)，看板见 [在线页面](https://qdljywz.github.io/arbor-anamnesis/)（源文件 [`experiment_dashboard.html`](../reports/experiment_dashboard.html)）。

复现命令与 scorecard 中的默认策略 ID 为 `pipeline_v2`。

## 仓库里已经能直接用的

- 对照过的默认编排（危险信号规则 + 独立 DiffDx）
- `kb/`（危险信号、科室、槽位、同义词）
- AA-Outpatient-Bench 与跑分入口
- Web 原型
- Direct / 纯规则 / 本系统同场对照

## 建议下一步

1. 挑三五个病例做前后输出对照（比只看表更容易讲清）  
2. 用一键脚本复现主表  
3. 换第二个模型，按同一协议重跑  
4. 小规模专家抽检  
5. 真多轮追问与槽位覆盖曲线  
6. 导诊用稳定 JSON  
7. 专科危险信号包  
8. 仅在分歧例上开 Deliberation，看加时是否值得  
