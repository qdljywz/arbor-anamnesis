# AA Innovation Evidence Report

| field | value |
|------|----|
| time | 2026-12-14T15:46:32 |
| model | Qwen2.5-7B-Instruct |
| N | 40 |
| pack | None |

## Results

| method | FNR↓ | under↓ | over | Hit@3↑ | slot↑ | latency_ms | FNR_CI95 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| qwen_direct | 0.200 | 0.250 | 0.175 | 0.575 | 0.075 | 4169 | [0.075, 0.325] |
| qwen_safety_pipeline | 0.000 | 0.075 | 0.200 | 0.250 | 0.408 | 0 | [0.000, 0.000] |
| qwen_pipeline_v2 | 0.000 | 0.075 | 0.200 | 0.825 | 0.408 | 3192 | [0.000, 0.000] |

## vs Direct

| method | ΔFNR | Δunder | ΔHit@3 | Δslot | FNR↓? | under OK? |
|--------|------|--------|--------|-------|-------|------------|
| qwen_safety_pipeline | -0.200 | -0.175 | -0.325 | +0.333 | True | True |
| qwen_pipeline_v2 | -0.200 | -0.175 | +0.250 | +0.333 | True | True |

## Deep metrics

| method | P | F1 | critFNR↓ | Hit@1 | Hit@3strict | dept | underSev | FA↓ | Hit3|RF | Hit3|nonRF |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| qwen_direct | 0.800 | 0.800 | 0.200 | 0.425 | 0.425 | 0.425 | 0.250 | 0.000 | 0.250 | 0.714 |
| qwen_safety_pipeline | 0.975 | 0.975 | 0.000 | 0.175 | 0.250 | 0.850 | 0.075 | 0.025 | 0.333 | 0.214 |
| qwen_pipeline_v2 | 0.975 | 0.975 | 0.000 | 0.650 | 0.625 | 0.850 | 0.075 | 0.025 | 0.750 | 0.857 |

## Pareto / tradeoff notes

- Tradeoff vs qwen_safety_pipeline: qwen_direct FNR=0.200 Hit@3=0.575
- Pareto improve vs qwen_safety_pipeline: qwen_pipeline_v2 (FNR 0.000≤0.000, Hit@3 0.825>0.250)
- Pareto improve vs qwen_direct: qwen_pipeline_v2 (FNR 0.000≤0.200, Hit@3 0.825>0.575)

## Takeaway

`pipeline_v2` Pareto-dominates Direct on FNR + Hit@3, and recovers Hit@3 vs rule-only gate without raising FNR.  
Data notes: `reports/DATA_AUTHORITY.md`. Value narrative: `docs/VALUE.md`.

## Artifact

- JSON: `reports/scorecard_aa_deep.json`
