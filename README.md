# Arbor Anamnesis

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

中文门诊预问诊系统：规则管危险信号与紧急度下限，模型单独写 DiffDx。同权实验表明，安全与鉴别可以一起改善，而不必二选一。

[实验看板](https://qdljywz.github.io/arbor-anamnesis/) · [项目定位](docs/POSITIONING.md) · [表述与范围](docs/PUBLIC_CLAIMS.md)

## 开源重点：门诊向实验指标

预问诊难验收，往往不是因为「没有分数」，而是分数不对题。选择题准确率说不清有没有漏危急；只报安全，又看不出鉴别还有没有用。本仓库把**可自动打分、按门诊任务设定的指标**当作开源交付的一部分，用来对照编排、做消融、改完还能回归。

| 指标 | 看什么 | 为什么重要 |
|------|--------|------------|
| 危险信号漏检 FNR | 危险信号有没有漏 | 漏了后面都错，安全硬指标 |
| 欠分诊 | 紧急度是否低于金标档 | 分诊是否保守过头或不够 |
| DiffDx Hit@3 | 前三鉴别是否打中金标方向 | 给医生/患者的信息是否有用 |
| 危险信号例 Hit@3 | 危急病例上的鉴别命中 | 防止「安全好看、危急例鉴别塌掉」 |
| 假阳性 | 无危险信号时是否误报 | 安全收紧后的成本 |

主对照在同一基座 **Qwen2.5-7B-Instruct**、AA-Outpatient-Bench（N=40）上完成：

| | Direct | Arbor Anamnesis |
|--|-------:|----------------:|
| 危险信号漏检 FNR | 0.200 | 0.000 |
| 欠分诊 | 0.250 | 0.075 |
| DiffDx Hit@3 | 0.575 | 0.825 |
| 危险信号例 Hit@3 | 0.250 | 0.750 |

假阳性约 2.5%。相对仅危险信号规则：FNR 同为 0，Hit@3 从约 0.25 回到 0.83——安全主要来自危险信号规则，鉴别回升主要来自独立 DiffDx。

完整表与分层指标：[AA_DEEP_METRICS_REPORT](reports/AA_DEEP_METRICS_REPORT.md)  
可视化看板：[在线打开](https://qdljywz.github.io/arbor-anamnesis/)  
评测集：[AA-Outpatient-Bench](datasets/aa_outpatient_bench/)（随仓开源）  
读数说明：[docs/VALUE.md](docs/VALUE.md) · 协议：[docs/evaluation_protocol.md](docs/evaluation_protocol.md)

## 系统怎么做

```text
主诉 → 危险信号检测 → 紧急度 / 科室
     → LLM DiffDx（默认）
     → 可选 Arbor Deliberation
     → 结构化输出与患者说明
```

| 对外称呼 | 策略 ID | 说明 |
|----------|---------|------|
| Direct | `direct` | 单次结构化生成，基线 |
| 仅危险信号规则 | `safety_pipeline` | 用来对照安全收益从哪来 |
| Arbor Anamnesis（默认） | `pipeline_v2` | 危险信号规则 + 独立 DiffDx |
| Arbor Deliberation | `deliberate_*` | 测试时搜索，按需开启 |

仓库还提供版本化 `kb/`、scorecard 指纹、API 与简单患者侧页面。改词表或 DiffDx 之后，可以用同一套指标看出变好还是变坏。

## 基座模型

主结果基于 **Qwen2.5-7B-Instruct**（通义千问）。权重不随仓分发：

- Hugging Face：https://huggingface.co/Qwen/Qwen2.5-7B-Instruct
- ModelScope（国内）：https://www.modelscope.cn/models/Qwen/Qwen2.5-7B-Instruct

感谢阿里云通义千问团队开源该模型。

## 快速开始

```bash
python -m venv .venv
# Windows: .\.venv\Scripts\activate
pip install -r requirements.txt

python -m eval.run_baselines --mode mock --out reports/scorecard_mock.json

uvicorn services.orchestrator.app:app --reload --port 8080
# http://127.0.0.1:8080
```

`requirements.txt` 覆盖 API、评测与 mock。若要用仓库脚本本地下载/托管 Qwen，或拉取公开数据集，再装可选依赖（先按本机 CUDA 安装 `torch`）：

```bash
pip install -r requirements-llm.txt
```

下载模型并启动本地 OpenAI 兼容服务后：

```bash
set AA_LLM_MODE=llm
set AA_LLM_BASE_URL=http://127.0.0.1:8000/v1
set AA_LLM_API_KEY=EMPTY
set AA_LLM_MODEL=Qwen2.5-7B-Instruct
python -m eval.run_aa_innov --limit 40 --strategies direct,safety_pipeline,pipeline_v2
```

## 目录

- `src/arbor_anamnesis/` — schema、指标、KB 读取  
- `kb/` — 危险信号、槽位、科室、同义词  
- `datasets/aa_outpatient_bench/` — 评测集  
- `services/reasoner/` — 流水线与 Deliberation  
- `services/orchestrator/` — API 与 Web UI  
- `eval/` — 评测  
- `reports/` — 报告与看板  

## 许可

[MIT](LICENSE) · [CONTRIBUTING](CONTRIBUTING.md) · [SECURITY](SECURITY.md) · [表述与范围](docs/PUBLIC_CLAIMS.md)
