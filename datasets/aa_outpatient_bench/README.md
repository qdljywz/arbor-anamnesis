# AA-Outpatient-Bench

面向中文门诊预问诊的合成评测集，用于同权对照 Direct、危险信号规则、`pipeline_v2` 等策略。

## 许可与来源

- 本目录为 **Arbor Anamnesis 自建合成 vignette**，不含真实患者病历。
- 随主仓库以 **MIT** 开源（见根目录 `LICENSE`）。
- 字段约定与使用范围见 [`docs/PUBLIC_CLAIMS.md`](../../docs/PUBLIC_CLAIMS.md)。

## 文件

| 文件 | 说明 |
|------|------|
| `cases.jsonl` | 200 例（40 精标种子 + 确定性扩写） |
| `schema.json` | 字段 schema |
| `generate_seed.py` | 生成脚本（可复现重建 `cases.jsonl`） |
| `clinician_sample.jsonl` | 抽检标注模板（空 annotation 字段） |

## 生成

```bash
python datasets/aa_outpatient_bench/generate_seed.py
```

## 引用评测时请写明

- 子集：例如 AA-40（`cases.jsonl` 前 40 条）或全量 200
- 策略与模型名
- KB 版本（scorecard 中的 `kb` 字段）

主结果示例：`reports/AA_DEEP_METRICS_REPORT.md`。标注流程：`docs/clinician_annotation_guide.md`。
