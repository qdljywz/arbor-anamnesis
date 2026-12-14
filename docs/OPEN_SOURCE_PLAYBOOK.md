# 开源端到端剧本

目标：让别人一眼看到**价值**，用**实验数字**站台，代码与证据包拿了就能跑。

## 0. 定定位（价值优先）

| 决策 | 选择 |
|------|------|
| 品类 | 中文门诊预问诊 / 分诊引导开源系统 |
| 默认主系统 | `pipeline_v2`（闸门 + 解耦 DiffDx） |
| 可选增强 | Arbor Deliberation（硬例加时） |
| 证据主场 | AA-Outpatient-Bench 同权对照 |
| 叙事核心 | 安全与鉴别帕累托改进（见 `VALUE.md`） |

落地：`POSITIONING.md` · `VALUE.md` · `PUBLIC_CLAIMS.md` · README 主结果表。

## 1. 证据放首页

1. README 第一屏放 **Direct vs pipeline_v2** 主表（FNR / 欠分诊 / Hit@3）。  
2. 第二论据：相对 `safety_pipeline` 的 Hit@3 回升 → 解耦 DiffDx 的设计价值。  
3. Scorecard 钉 `kb` 指纹、模型、N，方便别人引用与复现。

## 2. 清洁发布树

1. 公开路径只走自研编排与 Deliberation。  
2. 本地对照 / vendor 进 `opensource_exclude.txt`。  
3. `python scripts/prepare_opensource.py --scan-only` 通过后再拷贝发布树。

## 3. 门面与社区

- MIT · CONTRIBUTING · SECURITY · CITATION  
- Issue：功能想法 / 指标复现 / 安全改进  
- 欢迎「带你的模型跑同一张表」的 PR

## 4. 发布动作

1. 干净树推到公开远程。  
2. Release 附 frozen scorecard + dashboard，写清模型与 N。  
3. README / VALUE 数字与附件一致。  
4. 更新 `CITATION.cff` 的仓库 URL。

## 5. 发布后加分项

按 `VALUE.md` 路线图推进：Disagreement Pack ROI、案例故事页、多模型卡、真多轮 ASK、一键复现脚本。

## 最小验收

- [ ] README 主表与 deep scorecard 一致  
- [ ] POSITIONING / VALUE / PUBLIC_CLAIMS 口径一致且正向  
- [ ] `--scan-only` 通过  
- [ ] 公开 eval 入口可 import  
- [ ] scorecard 含 `kb` 指纹  
