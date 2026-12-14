# Contributing

欢迎贡献。最有价值的 PR 通常是：让主结果更好复现、让 KB / 指标更扎实、或把 `docs/VALUE.md` 路线图里的想法做成可跑功能。

## Before you open a PR

1. 患者侧文案保持预问诊 / 分诊引导语气。  
2. 不要提交 API key、私有权重或本地 vendor 树。  
3. 小 PR 优先：文档、指标、pipeline、UI 分开。  
4. 改打分或 KB YAML 时，更新 `docs/evaluation_protocol.md`，并让 scorecard 带上新的 `kb` 指纹。

## Dev setup

```bash
python -m venv .venv
# Windows: .\.venv\Scripts\activate
pip install -r requirements.txt
python -m eval.run_baselines --mode mock --out reports/scorecard_mock.json
```

## Tests / checks

- Mock smoke must pass.  
- Real LLM runs require `AA_LLM_BASE_URL` and must set `is_real_llm_run` honestly.  
- Do not report mock scores as model results.

## Safety

Red-flag and urgency changes need a short note in the PR: what FA / FNR / under-triage risk you considered.
