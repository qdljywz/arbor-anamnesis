# 项目定位

## 要解决的矛盾

做中文门诊预问诊时，系统通常要同时给出：要不要警惕危险信号、紧急度大概在哪一档、挂什么科、鉴别方向有哪些。  
难点在于：**偏安全**和**偏有用**经常互相挤压。模型一次生成，流程短，危险信号不够稳；规则管死，漏检下来了，鉴别列表却常常空到没有参考价值。产品上就会陷入「要么不敢用，要么不好用」。

Arbor Anamnesis 把这件事当成编排问题来做，而不是再堆一轮提示词，或默认上更重的推理。

## 我们给出的解法

默认路径是 **危险信号规则 + 独立 DiffDx**：

1. 规则负责危险信号与紧急度下限（强弱关键词、严重度线索、软升级）  
2. LLM 在危险信号规则之后单独生成 DiffDx  
3. 慢思考（Arbor Deliberation）只留给困难样本；当前实验未显示它该当默认  

价值不在「又能输出一段医疗话术」，而在于：**用同场对照证明，安全与鉴别可以一起改善，并且改善分别来自哪一层。**  
对工程团队来说，改词表、改 DiffDx、改是否加时，都可以用同一套门诊向指标做回归。

## 证据抓手

AA-Outpatient-Bench（随仓开源）+ scorecard。主表在 **Qwen2.5-7B-Instruct**（[Hugging Face](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct) / [ModelScope](https://www.modelscope.cn/models/Qwen/Qwen2.5-7B-Instruct)）、N=40 上：相对 Direct，FNR、欠分诊、Hit@3 同向变好；相对纯规则，FNR 持平为 0，Hit@3 回升。详见 [VALUE.md](VALUE.md)。

## 默认流程

```text
主诉 → 危险信号 → 紧急度 / 科室 → DiffDx
      → （可选）Deliberation
      → 患者说明
```

## 给谁

已经有模型能力，但缺「门诊预问诊怎么拆、怎么验收、改完怎么知道有没有倒退」的团队。  
若目标只是通用医疗闲聊或医学选择题评测，这个仓库对准的不是那条需求。

## 命名

| 名称 | 含义 |
|------|------|
| Arbor Anamnesis | 本系统 / 本仓库；默认即「危险信号规则 + 独立 DiffDx」 |
| Arbor Deliberation | 可选测试时搜索 |
| AA-Outpatient-Bench | 预问诊评测集 |
| `pipeline_v2` | 代码与 scorecard 里的默认策略 ID，不是对外产品名 |
