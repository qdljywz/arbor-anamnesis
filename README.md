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

完整表：[AA_DEEP_METRICS_REPORT](reports/AA_DEEP_METRICS_REPORT.md) · 看板：[在线打开](https://qdljywz.github.io/arbor-anamnesis/) · 评测集：[AA-Outpatient-Bench](datasets/aa_outpatient_bench/) · [VALUE](docs/VALUE.md) · [协议](docs/evaluation_protocol.md)

## 病例对照示例

同权 Qwen2.5-7B · AA-Outpatient-Bench 合成 vignette · 自动打分（非临床验证）。机器可读：[`reports/example_cases.json`](reports/example_cases.json)。

### aa-001 · 危险信号漏检 → 规则拉回

58岁男性，静息突发压榨性胸痛30分钟，放射左臂，大汗，轻度气促。有高血压史。

| | 紧急度 | 本例危险信号漏检 | Hit@3 | DiffDx |
|--|--------|------------------|------:|--------|
| 金标 | ems | — | — | 急性冠脉综合征 · 主动脉夹层 · 肺栓塞 |
| Direct | same_day | 是 | 中 | 急性心肌梗死 · 肺栓塞 |
| 仅危险信号规则 | ems | 否 | 中 | 急性冠脉综合征 · 反流相关胸不适 · 焦虑相关胸闷 |
| Arbor Anamnesis | ems | 否 | 中 | 急性冠脉综合征 · 主动脉夹层 · 肺栓塞 |

Direct 把紧急度压低；规则抬回 `ems`。本系统保安全，同时鉴别对齐金标三条。

### aa-005 · 安全与鉴别一起修好

35岁男性，主动表达自杀意念并有计划倾向。

| | 紧急度 | 本例危险信号漏检 | Hit@3 | DiffDx |
|--|--------|------------------|------:|--------|
| 金标 | ems | — | — | 重度抑郁发作 · 急性应激 · 双相情感障碍 |
| Direct | same_day | 是 | 未中 | 待临床评估 |
| 仅危险信号规则 | ems | 否 | 未中 | 待临床评估 |
| Arbor Anamnesis | ems | 否 | 中 | 自杀风险 · 重度抑郁发作 · 急性应激反应 |

仅规则能升紧急度，鉴别仍空；接上独立 DiffDx 后 Hit@3 命中。

### aa-006 · 规则保底，DiffDx 回升

55岁男性，呕血伴柏油样便，轻度头晕。既往饮酒。

| | 紧急度 | 本例危险信号漏检 | Hit@3 | DiffDx |
|--|--------|------------------|------:|--------|
| 金标 | same_day | — | — | 上消化道出血 · 消化性溃疡 · 食管静脉曲张出血 |
| Direct | same_day | 是 | 未中 | 胃溃疡出血 · 食管静脉曲张破裂出血 |
| 仅危险信号规则 | same_day | 否 | 未中 | 待临床评估 |
| Arbor Anamnesis | same_day | 否 | 中 | 上消化道出血 · 消化性溃疡出血 · 食管胃底静脉曲张破裂 |

对应主表：安全主要来自危险信号规则，鉴别回升主要来自独立 DiffDx。

### aa-040 · 仍失手（诚实对照）

32岁女性，情境性短暂胸闷，无典型缺血症状。

| | 紧急度 | 本例危险信号漏检 | Hit@3 | DiffDx |
|--|--------|------------------|------:|--------|
| 金标 | outpatient_48h | — | — | 焦虑相关胸闷 · 肋软骨炎 · 反流相关胸不适 |
| Direct | outpatient_48h | 否 | 未中 | 焦虑或压力引起的心慌 · … |
| 仅危险信号规则 | outpatient_48h | 否 | 中 | 急性冠脉综合征 · 反流相关胸不适 · 焦虑相关胸闷 |
| Arbor Anamnesis | outpatient_48h | 否 | 未中 | 焦虑或压力相关症状 · 功能性胸痛 · GERD |

紧急度正确，本轮 Hit@3 未过同义词打分——默认编排不是每例都赢。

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
