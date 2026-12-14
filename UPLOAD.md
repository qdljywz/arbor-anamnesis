# 维护者：上传 / 发布

面向维护者。贡献者请看 [CONTRIBUTING.md](CONTRIBUTING.md) 与 [docs/INSTALL.md](docs/INSTALL.md)。

干净发布树在 `release/arbor-anamnesis/`（由工作副本的 `scripts/prepare_opensource.py` 生成；该脚本本身不进入公开树）。

## 1. 重建发布树（可选）

在工作副本根目录：

```bash
python scripts/prepare_opensource.py --scan-only
python scripts/prepare_opensource.py --out release/arbor-anamnesis
```

## 2. 推送到远程

```bash
cd release/arbor-anamnesis
git remote add origin https://github.com/<org>/<repo>.git   # 若尚未配置
git push -u origin main
```

## 3. 核对门面

- [ ] `CITATION.cff` 的 `repository-code` / `url` 指向真实仓库与 Pages  
- [ ] GitHub About 描述与 README 首段一致（危险信号规则 + DiffDx）  
- [ ] Pages 能打开看板  
- [ ] `mock-smoke` workflow 绿  

## 4. 打 Release `v0.1.0`

正文建议只写：

- MIT  
- 主结果：Qwen2.5-7B-Instruct · AA-40 · 见 `reports/AA_DEEP_METRICS_REPORT.md`  
- 基座模型下载：HF / ModelScope 链接（权重不随仓）  
- 安装：`docs/INSTALL.md`  
- 范围：`docs/PUBLIC_CLAIMS.md`  

## 5. 上传前冒烟

```bash
pip install -r requirements.txt
python scripts/reproduce_main_table.py --mock
```
