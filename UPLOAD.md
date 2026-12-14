# 上传开源（按这个做即可）

本说明针对**干净发布目录** `release/arbor-anamnesis/`（已生成并完成首次 commit）。不要上传含 `third_party/` / `.hf-cache/` 的工作副本。

若需重建：

```bash
# 在工作副本根目录
python scripts/prepare_opensource.py --scan-only
python scripts/prepare_opensource.py --out release/arbor-anamnesis
```

## 1. 在托管平台新建空仓库

例如 GitHub：新建 **空** 仓库（不要勾选自动加 README）。

## 2. 推送发布目录

```bash
cd "C:\Arbor Anamnesis\release\arbor-anamnesis"
git remote add origin <你的仓库 HTTPS 或 SSH URL>
git push -u origin main
```

## 4. 改两处占位后可再推一次

- `CITATION.cff` 里的 `repository-code`
- （可选）GitHub About / 网站链接

## 5. 打 Release `v0.1.0`

Release 正文建议只写：

- MIT  
- 主结果：Qwen2.5-7B-Instruct · AA-40 · 见 `reports/AA_DEEP_METRICS_REPORT.md`  
- 基座模型下载：https://huggingface.co/Qwen/Qwen2.5-7B-Instruct （ModelScope：https://www.modelscope.cn/models/Qwen/Qwen2.5-7B-Instruct）  
- 范围：`docs/PUBLIC_CLAIMS.md`  

## 6. 本地冒烟（上传前可选）

```bash
pip install -r requirements.txt
python scripts/reproduce_main_table.py --mock
```
