# DDXPlus extrapolation (smoke)

| field | value |
|------|------|
| source | `datasets/public/ddxplus/validate_2k.jsonl` |
| n | 40 |
| method | heuristic_decision smoke (not Qwen outpatient pipeline) |
| rough token-overlap hit | 0.000 |

## Interpretation

- DDXPlus is a public differential dataset (English structured evidences).
- This smoke check only shows the artifact is loadable and a naive overlap baseline runs.
- It does not replace AA-Outpatient-Bench as the outpatient main conclusion.
- Full Qwen pipeline transfer would need evidence→Chinese vignette adaptation.

## Status

- validate_2k smoke: available when the public dump is present locally
- STCC / CMB: optional downloads; not required for the AA-40 main table
