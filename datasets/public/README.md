# 公开外推数据（本机下载，默认不随开源树再分发）

用于相对 AA-Outpatient-Bench 的外推与冒烟，**不是**门诊主结论数据源。

| 数据集 | 用途 | 获取方式 |
|--------|------|----------|
| CMB | 中文医学推理对照 | `scripts/download_public_datasets.py` / `download_cmb_exam*.py` |
| DDXPlus | 鉴别结构外推烟测 | 同上 |
| STCC 等 | 分诊外推（若可用） | 同上 |

依赖：先 `pip install -r requirements.txt`，再 `pip install -r requirements-llm.txt`（含 `datasets` / `huggingface_hub` / `modelscope`）。细节见 [`docs/INSTALL.md`](../../docs/INSTALL.md)。

## 开源发布约定

- **随仓库开源的是**：本 README、下载脚本、评测入口说明。  
- **不随公开树再打包的是**：已下载的 `cmb/`、`ddxplus/`、`stcc/`、`manifest.json` 等原始拷贝。  
- 使用前请遵守各数据集自身许可与引用要求；勿将第三方数据改挂为本项目自有数据。

主评测集请使用：`datasets/aa_outpatient_bench/`（自建合成，MIT）。
