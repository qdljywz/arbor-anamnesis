# Arbor Anamnesis

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

门诊预问诊里，真正难的不是「让模型说话」，而是同时做成两件事：危险信号尽量别漏，鉴别列表还要写得有用。只靠一次生成，漏检会冒出来；规则收太紧，鉴别又容易变空。两边互相打架，是这类系统常见的失败方式。

Arbor Anamnesis 给出的答案是把职责拆开：规则管红旗和紧急度下限，模型单独写 DiffDx。默认策略 `pipeline_v2` 在同一 Qwen2.5-7B 上相对 Direct，漏检和欠分诊都下降，Hit@3 上升；相对「只有规则」的路径，FNR 仍为 0，Hit@3 从约 0.25 回到 0.83。也就是说，安全可以靠闸门稳住，鉴别不必跟着一起牺牲。

仓库里同时放进可跑的编排、版本化知识面、AA-Outpatient-Bench 和 scorecard。改红旗词表或 DiffDx 步骤之后，能直接看出变好还是变坏——这比再换一个更大的模型更贴近预问诊要解决的问题。

[项目定位](docs/POSITIONING.md) · [实验结果](docs/VALUE.md) · [表述与范围](docs/PUBLIC_CLAIMS.md)

## 主要结果（Qwen2.5-7B，N=40）

| | Direct | pipeline_v2 |
|--|-------:|------------:|
| 红旗漏检 FNR | 0.200 | 0.000 |
| 欠分诊 | 0.250 | 0.075 |
| DiffDx Hit@3 | 0.575 | 0.825 |
| 红旗例 Hit@3 | 0.250 | 0.750 |

假阳性约 2.5%。完整表与分层指标见 [AA_DEEP_METRICS_REPORT](reports/AA_DEEP_METRICS_REPORT.md)，可视化见 [experiment_dashboard.html](reports/experiment_dashboard.html)。评测集 [AA-Outpatient-Bench](datasets/aa_outpatient_bench/) 随仓开源。

## 这里实际交付什么

1. **一条已经对照过的默认路径** — `pipeline_v2`：闸门 + 独立 DiffDx，不是空白脚手架。  
2. **能指认贡献的对照** — Direct / 纯规则 / v2 同场，分得清安全与鉴别各自从哪一层来。  
3. **按门诊设的指标与基准** — FNR、欠分诊、Hit@3、红旗分层；主集是中文预问诊 vignette，不是选择题刷分。  
4. **可改的知识面** — `kb/` 里红旗、科室、槽位带版本，scorecard 记下指纹。  
5. **可点的闭环** — API、简单患者侧页面、评测入口在同一仓库。

Arbor Deliberation（测试时搜索）保留给困难样本；当前设定下未稳定超过流水线，故不默认开启。

## 快速开始

```bash
python -m venv .venv
# Windows: .\.venv\Scripts\activate
pip install -r requirements.txt

python -m eval.run_baselines --mode mock --out reports/scorecard_mock.json

uvicorn services.orchestrator.app:app --reload --port 8080
# http://127.0.0.1:8080
```

连接本地 OpenAI 兼容推理服务：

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
     → LLM DiffDx（pipeline_v2，默认）
     → 可选 Arbor Deliberation
     → 结构化输出与患者说明
```

| 策略 | 说明 |
|------|------|
| `direct` | 单次结构化生成，基线 |
| `safety_pipeline` | 以规则为主，对照安全收益来源 |
| `pipeline_v2` | 默认主系统 |
| `deliberate_*` | 测试时搜索，按需 |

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

上传开源步骤见 [UPLOAD.md](UPLOAD.md)。
