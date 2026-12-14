# Contributing

欢迎贡献。最有价值的 PR 通常是：让主结果更好复现、让 KB / 指标更扎实、或把 `docs/VALUE.md` 路线图里的想法做成可跑功能。

## Before you open a PR

1. 患者侧文案保持预问诊 / 分诊引导语气。  
2. 不要提交 API key、私有权重或本地 vendor 树。  
3. 小 PR 优先：文档、指标、pipeline、UI 分开。  
4. 改打分或 KB YAML 时，更新 `docs/evaluation_protocol.md`，并让 scorecard 带上新的 `kb` 指纹。  
5. 公开中文表述统一用「危险信号」，不要再写「红旗 / 闸门」。

## Dev setup

见 [`docs/INSTALL.md`](docs/INSTALL.md)。最短路径：

```bash
python -m venv .venv
# Windows: .\.venv\Scripts\activate
pip install -r requirements.txt
python scripts/reproduce_main_table.py --mock
```

## Tests / checks

- Mock smoke 必须通过（与 `.github/workflows/mock-smoke.yml` 一致）。  
- 真实 LLM 跑分需要 `AA_LLM_BASE_URL`，且 scorecard 须如实写 `is_real_llm_run`。  
- 不要把 mock 分数写成模型结果。

## Safety

改危险信号规则或紧急度逻辑时，PR 里简短说明你考虑过的假阳性 / FNR / 欠分诊风险。
