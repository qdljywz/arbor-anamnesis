# 开源发布清单

定位：[POSITIONING.md](POSITIONING.md) · 价值：[VALUE.md](VALUE.md) · 安装：[INSTALL.md](INSTALL.md) · 维护者上传：[UPLOAD.md](../UPLOAD.md)

## A. 门面

- [x] POSITIONING / VALUE / PUBLIC_CLAIMS  
- [x] README 主结果与价值叙事  
- [x] INSTALL（依赖拆分、环境变量、本地 Qwen）  
- [x] LICENSE / CONTRIBUTING / SECURITY  
- [x] Issue 模板 / mock CI / Pages  
- [x] `scripts/reproduce_main_table.py`  
- [x] `CITATION.cff`（含 `repository-code`）  
- [x] 患者页默认策略 = `pipeline_v2`（Arbor Anamnesis）  

## B. 干净树

工作副本：

```bash
python scripts/prepare_opensource.py --scan-only
python scripts/prepare_opensource.py --out release/arbor-anamnesis
```

- [x] 排除 third_party / 私有谱系 / 第三方 raw 数据 / 本地 vendor  
- [x] 禁词扫描通过  
- [x] `requirements.txt` / `requirements-llm.txt` / `pyproject.toml` 对齐且注明用途  

## C. 证据

- [x] `datasets/aa_outpatient_bench/`  
- [x] `reports/scorecard_aa_deep.json` 等白名单 scorecard  
- [x] dashboard + AA_DEEP_METRICS_REPORT + DATA_AUTHORITY  

## D. 发布动作

1. 推送 `release/arbor-anamnesis` 到远程  
2. 确认 Pages 与 mock-smoke  
3. 打 Release `v0.1.0`（正文见 `docs/RELEASE_NOTES_v0.1.0.md`）  
