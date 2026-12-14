# 开源维护说明

目标：公开材料说清楚价值，主表与证据一致，别人拿了就能跑。

## 定位

| 决策 | 选择 |
|------|------|
| 品类 | 中文门诊预问诊 / 分诊引导 |
| 默认系统 | Arbor Anamnesis = 危险信号规则 + 解耦 DiffDx（策略 ID `pipeline_v2`） |
| 可选增强 | Arbor Deliberation（硬例加时） |
| 证据主场 | AA-Outpatient-Bench 同权对照 |
| 叙事核心 | 安全与鉴别可同时改善（见 `VALUE.md`） |

相关文档：`POSITIONING.md` · `VALUE.md` · `PUBLIC_CLAIMS.md` · README 主结果表。

## 证据放首页

1. README 放 Direct vs Arbor Anamnesis 主表（FNR / 欠分诊 / Hit@3）。  
2. 第二论据：相对 `safety_pipeline` 的 Hit@3 回升。  
3. Scorecard 钉 `kb` 指纹、模型、N。

## 清洁发布树

1. 公开路径只走自研编排与可选 Deliberation。  
2. 中间试验产物进 `opensource_exclude.txt`。  
3. `python scripts/prepare_opensource.py --scan-only` 通过后再拷贝发布树。

## 门面与社区

- MIT · CONTRIBUTING · SECURITY · CITATION  
- Issue：功能想法 / 指标复现 / 安全改进  
- 欢迎带其它模型跑同一张表的 PR

## 发布动作

1. 干净树推到公开远程。  
2. Release 附 frozen scorecard + dashboard，写清模型与 N。  
3. README / VALUE 数字与附件一致。  
4. 更新 `CITATION.cff` 的仓库 URL。

## 最小验收

- [ ] README 主表与 deep scorecard 一致  
- [ ] POSITIONING / VALUE / PUBLIC_CLAIMS 口径一致  
- [ ] `--scan-only` 通过  
- [ ] 公开 eval 入口可 import  
- [ ] scorecard 含 `kb` 指纹  
