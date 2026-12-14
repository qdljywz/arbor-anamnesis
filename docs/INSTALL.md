# 安装与运行

## 依赖怎么分（先看这里）

仓库里有 **两个** requirements 文件，不是重复，是「默认 / 可选」：

| 文件 | 什么时候装 | 需要 GPU / 权重？ |
|------|------------|-------------------|
| **`requirements.txt`** | **默认只装这个** | 否 |
| **`requirements-llm.txt`** | 仅当要用本仓 `download_qwen` / `serve_qwen_openai` / 公开数据集下载脚本 | 本地托管模型时需要；只调远程 API 则不必装 |

判定规则：

1. 想跑 API、患者页、mock → 只装 `requirements.txt`。  
2. 已有 vLLM / Ollama / 其它 OpenAI 兼容端点，要跑真模型评测 → **仍只装** `requirements.txt`（通过 `AA_LLM_BASE_URL` 连接）。  
3. 要在本机用本仓脚本下载并托管 Qwen，或下载 CMB/DDXPlus → 先自行安装匹配的 CUDA `torch`，再装 `requirements-llm.txt`。

`pyproject.toml` 的 `dependencies` 与 `requirements.txt` 对齐；`[project.optional-dependencies] llm` 对应 `requirements-llm.txt`。可选：`pip install -e .`（仍建议同时装 `requirements.txt`，与 CI 一致）。

评测脚本会把仓库根与 `src/` 加入 `sys.path`，**不必**先 editable install 也能 `python -m eval.*`。

## 最小可跑（mock）

```bash
python -m venv .venv
# Windows: .\.venv\Scripts\activate
pip install -r requirements.txt

python -m eval.run_baselines --mode mock --out reports/scorecard_mock.json
# 或
python scripts/reproduce_main_table.py --mock

uvicorn services.orchestrator.app:app --reload --port 8080
# http://127.0.0.1:8080
```

Mock 结果方法名是 `mock_*`，**不能**写成 Qwen / 模型成绩。

## 真实 Qwen2.5-7B（复现主表）

权重不随仓。任选其一：

- Hugging Face：https://huggingface.co/Qwen/Qwen2.5-7B-Instruct  
- ModelScope：https://www.modelscope.cn/models/Qwen/Qwen2.5-7B-Instruct  

本仓脚本路径（需先装好 CUDA `torch`，再装 `requirements-llm.txt`）：

```bash
pip install -r requirements-llm.txt
python scripts/download_qwen.py --model Qwen/Qwen2.5-7B-Instruct
python scripts/serve_qwen_openai.py --model Qwen/Qwen2.5-7B-Instruct --port 8000
```

另开终端：

```bash
# Windows cmd
set AA_LLM_MODE=llm
set AA_LLM_BASE_URL=http://127.0.0.1:8000/v1
set AA_LLM_API_KEY=EMPTY
set AA_LLM_MODEL=Qwen/Qwen2.5-7B-Instruct

python -m eval.run_aa_innov --limit 40 --strategies direct,safety_pipeline,pipeline_v2
# 或
python scripts/reproduce_main_table.py --limit 40
```

也可把 `AA_LLM_BASE_URL` 指到任何 OpenAI 兼容服务（vLLM、Ollama 等），不必用本仓 `serve_qwen_openai.py`。

## 环境变量

| 变量 | 默认 | 含义 |
|------|------|------|
| `AA_LLM_MODE` | `mock` | `mock` = 启发式；`llm` = 调远程/本地 OpenAI 兼容接口 |
| `AA_LLM_BASE_URL` | （空） | 如 `http://127.0.0.1:8000/v1`；未设时强制走 mock |
| `AA_LLM_API_KEY` | `EMPTY` | 本地服务可填占位 |
| `AA_LLM_MODEL` | `Qwen2.5-7B-Instruct` | 写入 scorecard 的模型名 |
| `AA_DELIB_ROLLOUTS` | 评测约 `4`–`8` | Deliberation 展开次数 |
| `AA_DELIB_LLM_PROPOSALS` | （可选） | Deliberation 提议侧开关 |
| `AA_DELIB_LLM_VERIFY` | `1` | Deliberation 校验侧；`0` 关闭 |

只有 scorecard 里 `is_real_llm_run: true` 才能称为真实模型对照。协议见 [`evaluation_protocol.md`](evaluation_protocol.md)。

## 患者页策略选项

UI 默认应选 **Arbor Anamnesis**（策略 ID `pipeline_v2`）。Direct / 仅危险信号规则 / Deliberation 用于对照，不是主结论路径。

## 公开外推数据（可选）

```bash
python scripts/download_public_datasets.py
```

原始 `*.jsonl` **不**随开源树再分发；说明见 `datasets/public/README.md`。主结论只用 `datasets/aa_outpatient_bench/`。
