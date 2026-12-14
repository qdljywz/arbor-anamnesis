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

主对照在同一基座 **Qwen2.5-7B-Instruct**、AA-Outpatient-Bench（N=40）上完成，含消融：

| | 单次生成（基线） | 仅危险信号规则（消融） | Arbor Anamnesis |
|--|-----------------:|----------------------:|----------------:|
| 危险信号漏检 FNR | 0.200 | **0.000** | **0.000** |
| 欠分诊 | 0.250 | 0.075 | 0.075 |
| DiffDx Hit@3 | 0.575 | 0.250 | **0.825** |
| 危险信号例 Hit@3 | 0.250 | 0.333 | **0.750** |

读法：规则消融把 FNR 压到 0，但 Hit@3 掉到约 0.25；接上独立 DiffDx 后 Hit@3 回到 0.83，FNR 仍为 0。假阳性约 2.5%。  
「单次生成」= 模型一次出 JSON，不加危险信号规则（代码里曾叫 Direct）。

完整表：[AA_DEEP_METRICS_REPORT](reports/AA_DEEP_METRICS_REPORT.md) · 看板：[在线打开](https://qdljywz.github.io/arbor-anamnesis/) · 评测集：[AA-Outpatient-Bench](datasets/aa_outpatient_bench/) · [VALUE](docs/VALUE.md) · [协议](docs/evaluation_protocol.md)

## 一眼看懂：几例对照

三种做法对照：**单次生成**（基线）· **仅危险信号规则**（消融）· **本系统**。同权 Qwen2.5-7B · 自动打分 · 非临床验证。  
细表：[看板](https://qdljywz.github.io/arbor-anamnesis/#examples) · [EXAMPLE_CASES](reports/EXAMPLE_CASES.md)

**胸痛大汗**  
> 「胸口像被石头压着，痛了半小时，出了很多汗，有点喘。」

| | 单次生成 | 仅危险信号规则 | 本系统 |
|--|----------|----------------|--------|
| 紧急度 | 当日（偏松） | 急救 | **急救** |
| 危险信号 | 漏了 | 抓住 | **抓住** |
| 鉴别 | 心梗、肺栓塞 | 有，但偏杂 | **对齐 ACS / 夹层 / 肺栓塞** |

**想结束生命**  
> 「真的不想活了，已经想过怎么结束。」

| | 单次生成 | 仅危险信号规则 | 本系统 |
|--|----------|----------------|--------|
| 紧急度 | 当日（偏松） | 急救 | **急救** |
| 鉴别 | 空的 | 仍空 | **抑郁 / 急性应激方向命中** |

**呕血黑便**  
> 「吐了血，大便发黑，有点晕。」

| | 单次生成 | 仅危险信号规则 | 本系统 |
|--|----------|----------------|--------|
| 危险信号 | 漏了 | 抓住 | **抓住** |
| 鉴别 | 未中 | 塌成「待评估」 | **上消化道出血方向命中** |

**紧张性短暂胸闷（仍失手）**  
> 「开会一紧张胸口闷一下，很快就好了。」

紧急度对了，但本轮鉴别表述没过同义词打分——不是每例都赢。

## 系统怎么做

```text
主诉 → 危险信号检测 → 紧急度 / 科室
     → LLM DiffDx（默认）
     → 可选 Arbor Deliberation
     → 结构化输出与患者说明
```

| 对外称呼 | 策略 ID | 说明 |
|----------|---------|------|
| 单次生成（基线） | `direct` | 模型一次结构化输出，无危险信号规则 |
| 仅危险信号规则（消融） | `safety_pipeline` | 看清安全收益从哪来；鉴别会塌 |
| Arbor Anamnesis（默认） | `pipeline_v2` | 危险信号规则 + 独立 DiffDx |
| Arbor Deliberation | `deliberate_*` | 测试时搜索，按需开启 |

仓库还提供版本化 `kb/`、scorecard 指纹、API 与简单患者侧页面。改词表或 DiffDx 之后，可以用同一套指标看出变好还是变坏。

## 基座模型

主结果基于 **Qwen2.5-7B-Instruct**（通义千问）。权重不随仓分发：

- Hugging Face：https://huggingface.co/Qwen/Qwen2.5-7B-Instruct
- ModelScope（国内）：https://www.modelscope.cn/models/Qwen/Qwen2.5-7B-Instruct

感谢阿里云通义千问团队开源该模型。

## 快速开始

完整安装、环境变量与本地 Qwen 步骤见 **[docs/INSTALL.md](docs/INSTALL.md)**。

### 两个 requirements 怎么选

| 文件 | 什么时候装 | 装完能做什么 |
|------|------------|--------------|
| **`requirements.txt`（默认只装这个）** | 克隆后第一步 | API、患者页、mock 评测；若你**已有** OpenAI 兼容端点，也可直接跑真模型评测 |
| **`requirements-llm.txt`（可选）** | 要用本仓脚本下载/托管 Qwen，或拉 CMB/DDXPlus 等外推数据时 | `scripts/download_qwen.py`、`serve_qwen_openai.py`、`download_public_datasets.py` 等；**先**按本机 CUDA 装好 `torch`，再装这一份 |

多数贡献者 / 评阅者：**只装 `requirements.txt` 即可**。不要两份一起盲装。

```bash
python -m venv .venv
# Windows: .\.venv\Scripts\activate
pip install -r requirements.txt

python -m eval.run_baselines --mode mock --out reports/scorecard_mock.json
# 或: python scripts/reproduce_main_table.py --mock

uvicorn services.orchestrator.app:app --reload --port 8080
# http://127.0.0.1:8080  （UI 默认策略 = Arbor Anamnesis / pipeline_v2）
```

复现主表（已有 OpenAI 兼容端点时，**仍只需** `requirements.txt`）：

```bash
set AA_LLM_MODE=llm
set AA_LLM_BASE_URL=http://127.0.0.1:8000/v1
set AA_LLM_API_KEY=EMPTY
set AA_LLM_MODEL=Qwen/Qwen2.5-7B-Instruct
python -m eval.run_aa_innov --limit 40 --strategies direct,safety_pipeline,pipeline_v2
```

若要在本机用仓库脚本起 Qwen 服务，见 [INSTALL · 真实 Qwen](docs/INSTALL.md#真实-qwen25-7b复现主表)。
## 目录

- `src/arbor_anamnesis/` — schema、指标、KB 读取  
- `kb/` — 危险信号、槽位、科室、同义词  
- `datasets/aa_outpatient_bench/` — 评测集  
- `services/reasoner/` — 流水线与 Deliberation  
- `services/orchestrator/` — API 与 Web UI  
- `eval/` — 评测  
- `scripts/` — 复现、下载模型/数据、本地托管  
- `reports/` — 报告与看板  
- `docs/INSTALL.md` — 安装与环境变量  

## 许可

[MIT](LICENSE) · [CONTRIBUTING](CONTRIBUTING.md) · [SECURITY](SECURITY.md) · [表述与范围](docs/PUBLIC_CLAIMS.md)
