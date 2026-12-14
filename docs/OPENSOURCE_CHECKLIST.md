# 开源发布清单

定位：[POSITIONING.md](POSITIONING.md) · 价值：[VALUE.md](VALUE.md) · 上传步骤：[UPLOAD.md](../UPLOAD.md)

## A. 门面

- [x] POSITIONING / VALUE / PUBLIC_CLAIMS
- [x] README 主结果与价值叙事
- [x] LICENSE / CONTRIBUTING / SECURITY
- [x] Issue 模板 / mock CI
- [x] `scripts/reproduce_main_table.py`
- [x] `UPLOAD.md`
- [ ] `CITATION.cff` 的 `repository-code`（有真实远程后再改）

## B. 干净树

```bash
python scripts/prepare_opensource.py --scan-only
python scripts/prepare_opensource.py --out release/arbor-anamnesis
```

- [x] 排除 third_party / 私有谱系 / 第三方 raw 数据 / 本地 vendor
- [x] 禁词扫描通过

## C. 证据

- [x] `datasets/aa_outpatient_bench/`
- [x] `reports/scorecard_aa_deep.json` 等白名单 scorecard
- [x] dashboard + AA_DEEP_METRICS_REPORT + DATA_AUTHORITY

## D. 你需要做的上传动作

1. 在 GitHub/Gitee 等建**空**仓库  
2. `cd release/arbor-anamnesis` → `git remote add` → `git push`  
3. 改 `CITATION.cff` 远程 URL 后再推一次  
4. 打 Release `v0.1.0`（正文见 `docs/RELEASE_NOTES_v0.1.0.md`）  
