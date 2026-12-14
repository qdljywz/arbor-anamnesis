# Arbor Anamnesis

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

门诊预问诊真正难的，不是让模型多说几句，而是同时做成两件事：危险信号尽量别漏，鉴别列表还要写得有用。只靠一次生成，漏检容易冒出来；规则收得太紧，鉴别又常被压空。两边互相挤压，是这类系统常见的失败方式。

**Arbor Anamnesis** 的做法是把职责拆开：规则管红旗和紧急度下限，模型单独写 DiffDx。在同一基座 **Qwen2.5-7B-Instruct** 上相对 Direct，漏检和欠分诊都下降，Hit@3 上升；相对「只有规则」的路径，FNR 仍为 0，Hit@3 从约 0.25 回到 0.83。安全靠闸门稳住，鉴别不必跟着一起牺牲。

仓库里一并提供可跑的编排、版本化知识面、AA-Outpatient-Bench 和 scorecard。改红旗词表或 DiffDx 步骤之后，可以直接看出变好还是变坏——这比再换一个更大的模型，更贴近预问诊要解决的问题。

[项目定位](docs/POSITIONING.md) · [实验结果](docs/VALUE.md) · [表述与范围](docs/PUBLIC_CLAIMS.md)

## 基座模型

主结果与对照实验均在 **Qwen2.5-7B-Instruct**（通义千问）上完成。权重不随本仓库分发，请自行下载后接入本地 OpenAI 兼容推理服务：

- Hugging Face：https://huggingface.co/Qwen/Qwen2.5-7B-Instruct
- ModelScope（国内）：https://www.modelscope.cn/models/Qwen/Qwen2.5-7B-Instruct

感谢阿里云通义千问团队开源该模型。

## 主要结果（Qwen2.5-7B-Instruct，N=40）

| | Direct | Arbor Anamnesis |
|--|-------:|----------------:|
| 红旗漏检 FNR | 0.200 | 0.000 |
| 欠分诊 | 0.250 | 0.075 |
| DiffDx Hit@3 | 0.575 | 0.825 |
| 红旗例 Hit@3 | 0.250 | 0.750 |

假阳性约 2.5%。完整表与分层指标见 [AA_DEEP_METRICS_REPORT](reports/AA_DEEP_METRICS_REPORT.md)；可视化看板：[在线打开](https://qdljywz.github.io/arbor-anamnesis/)（源文件 [`reports/experiment_dashboard.html`](reports/experiment_dashboard.html)）。评测集 [AA-Outpatient-Bench](datasets/aa_outpatient_bench/) 随仓开源。

复现时默认编排的策略 ID 为 `pipeline_v2`（闸门 + 独立 DiffDx）。

## 仓库交付

1. **默认识别路径** — 红旗闸门 + 独立 DiffDx，已做过同场对照。  
2. **可拆贡献的对照** — Direct / 纯规则 / 本系统同场，分得清安全与鉴别各自来自哪一层。  
3. **门诊向指标与基准** — FNR、欠分诊、Hit@3、红旗分层；主集是中文预问诊 vignette。  
4. **可改的知识面** — `kb/` 中红旗、科室、槽位带版本，scorecard 记下指纹。  
5. **可跑的原型** — API、简单患者侧页面与评测入口在同一仓库。

Arbor Deliberation（测试时搜索）留给困难样本；当前设定下未稳定超过默认流水线，因此不默认开启。

## 快速开始

```bash
python -m venv .venv
# Windows: .\.venv\Scripts\activate
pip install -r requirements.txt

python -m eval.run_baselines --mode mock --out reports/scorecard_mock.json

uvicorn services.orchestrator.app:app --reload --port 8080
# http://127.0.0.1:8080
```

先下载 [Qwen2.5-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct)（或 [ModelScope](https://www.modelscope.cn/models/Qwen/Qwen2.5-7B-Instruct)），启动本地 OpenAI 兼容服务后：

```bash
set AA_LLM_MODE=llm
set AA_LLM_BASE_URL=http://127.0.0.1:8000/v1
set AA_LLM_API_KEY=EMPTY
set AA_LLM_MODEL=Qwen2.5-7B-Instruct
python -m eval.run_aa_innov --limit 40 --strategies direct,safety_pipeline,pipeline_v2
```

## 系统结构

```text
主诉 → 红旗检测 → 紧急度 / 科室
     → LLM DiffDx（默认）
     → 可选 Arbor Deliberation
     → 结构化输出与患者说明
```

| 对外称呼 | 策略 ID | 说明 |
|----------|---------|------|
| Direct | `direct` | 单次结构化生成，基线 |
| 纯规则闸门 | `safety_pipeline` | 用来对照安全收益从哪来 |
| Arbor Anamnesis（默认） | `pipeline_v2` | 闸门 + 独立 DiffDx |
| Arbor Deliberation | `deliberate_*` | 测试时搜索，按需开启 |

## 目录

- `src/arbor_anamnesis/` — schema、指标、KB 读取  
- `kb/` — 红旗、槽位、科室、同义词  
- `datasets/aa_outpatient_bench/` — 评测集  
- `services/reasoner/` — 流水线与 Deliberation  
- `services/orchestrator/` — API 与 Web UI  
- `eval/` — 评测  
- `reports/` — 报告与看板  

## 许可

[MIT](LICENSE) · [CONTRIBUTING](CONTRIBUTING.md) · [SECURITY](SECURITY.md) · [表述与范围](docs/PUBLIC_CLAIMS.md)
