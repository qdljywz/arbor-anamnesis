# 上传开源（按这个做即可）

本说明针对**干净发布目录**（推荐：`release/arbor-anamnesis/`，由 `prepare_opensource` 生成）。不要直接打包含 `third_party/` 的工作副本。

## 1. 生成干净树（在本机工作副本执行）

```bash
python scripts/prepare_opensource.py --scan-only
python scripts/prepare_opensource.py --out release/arbor-anamnesis
```

## 2. 在托管平台新建空仓库

例如 GitHub：新建 **空** 仓库（不要勾选自动加 README）。

## 3. 推送发布目录

```bash
cd release/arbor-anamnesis
# 若尚未 init（脚本可能已建好）：
# git init
# git add -A
# git commit -m "Release v0.1.0: Arbor Anamnesis public tree"

git remote add origin <你的仓库 HTTPS 或 SSH URL>
git branch -M main
git push -u origin main
```

## 4. 改两处占位后可再推一次

- `CITATION.cff` 里的 `repository-code`
- （可选）GitHub About / 网站链接

## 5. 打 Release `v0.1.0`

Release 正文建议只写：

- MIT  
- 主结果：Qwen2.5-7B · AA-40 · 见 `reports/AA_DEEP_METRICS_REPORT.md`  
- 范围：`docs/PUBLIC_CLAIMS.md`  

## 6. 本地冒烟（上传前可选）

```bash
pip install -r requirements.txt
python scripts/reproduce_main_table.py --mock
```
