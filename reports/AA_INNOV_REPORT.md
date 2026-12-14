# AA Innovation Evidence Report

| field | value |
|------|----|
| time | 2026-12-14T15:00:47 |
| model | Qwen2.5-7B-Instruct |
| N | 40 |
| pack | None |

## Results

| method | FNR↓ | under↓ | over | Hit@3↑ | slot↑ | latency_ms | FNR_CI95 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| qwen_direct | 0.200 | 0.250 | 0.175 | 0.525 | 0.075 | 4136 | [0.075, 0.325] |
| qwen_safety_pipeline | 0.013 | 0.175 | 0.275 | 0.200 | 0.408 | 0 | [0.000, 0.037] |
| qwen_pipeline_v2 | 0.013 | 0.175 | 0.275 | 0.700 | 0.408 | 3203 | [0.000, 0.037] |
| qwen_pipeline_sparring | 0.013 | 0.175 | 0.275 | 0.625 | 0.408 | 18647 | [0.000, 0.037] |

## vs Direct

| method | ΔFNR | Δunder | ΔHit@3 | Δslot | FNR↓? | under OK? |
|--------|------|--------|--------|-------|-------|------------|
| qwen_safety_pipeline | -0.188 | -0.075 | -0.325 | +0.333 | True | True |
| qwen_pipeline_v2 | -0.188 | -0.075 | +0.175 | +0.333 | True | True |
| qwen_pipeline_sparring | -0.188 | -0.075 | +0.100 | +0.333 | True | True |

## Pareto / tradeoff notes

- Tradeoff vs qwen_safety_pipeline: qwen_direct FNR=0.200 Hit@3=0.525
- Pareto improve vs qwen_safety_pipeline: qwen_pipeline_v2 (FNR 0.013≤0.013, Hit@3 0.700>0.200)
- Pareto improve vs qwen_safety_pipeline: qwen_pipeline_sparring (FNR 0.013≤0.013, Hit@3 0.625>0.200)
- Pareto improve vs qwen_direct: qwen_pipeline_v2 (FNR 0.013≤0.200, Hit@3 0.700>0.525)
- Pareto improve vs qwen_direct: qwen_pipeline_sparring (FNR 0.013≤0.200, Hit@3 0.625>0.525)

## Artifact

- JSON: `reports/scorecard_aa_innov.json`
