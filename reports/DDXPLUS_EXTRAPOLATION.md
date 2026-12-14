# DDXPlus extrapolation (smoke)

| field | value |
|------|------|
| source | `C:/Arbor Anamnesis/datasets/public/ddxplus/validate_2k.jsonl` |
| n | 40 |
| method | heuristic_decision smoke (not Qwen outpatient pipeline) |
| rough token-overlap hit | 0.000 |

## Interpretation

- DDXPlus is a **public** differential dataset (English structured evidences).
- This smoke check only shows the artifact is loadable and a naive overlap baseline runs.
- It does **not** replace AA-Outpatient-Bench as the outpatient business conclusion.
- Full Qwen pipeline transfer would need evidence→Chinese vignette adaptation (out of this smoke).

## Status

- downloaded: yes (validate_2k)
- STCC / CMB download: failed in this environment (HF cache path issues)
