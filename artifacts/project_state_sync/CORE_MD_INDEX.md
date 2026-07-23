# DiffGuide-CBS 核心 Markdown 索引

审计时间：2026-07-23T08:17:01+08:00 起；仓库：`D:/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter`；审计为只读核验。Markdown 总数为 86（排除 `third_party/`、`.venv/`、构建缓存）。以下按决策相关性索引；文件状态为审计开始时状态。

## P0：当前决策必读

| 文件 | 用途 | 自报状态/当前结论 | 最近修改 commit | 权威性/冲突 |
|---|---|---|---|---|
| `AGENTS.md` | 执行纪律 | 约束文件读写和任务顺序 | 历史提交，未在 V1-2R 三提交中修改 | 执行权威；无内容冲突 |
| `TASKS.md` | 当前任务队列 | 自报 V1-2R `PASS`，V1-3 锁定 | `537f8ef` | 当前队列权威；旧段落较少，但仍需与底层证据分开 |
| `PROJECT_STATUS.md` | 当前 Gate 与历史状态 | 自报 V1-2R `PASS`，论文规模 `BLOCKED_BY_IDEA_MVP` | `537f8ef` | 顶部 PLAN-REV-1 权威；后部历史“当前状态”易造成冲突 |
| `docs/07_FROZEN_RESEARCH_CONTRACT_V1.md` | 方法、边界、冻结合同 | Idea-first；V1/V2 MVP 在论文工程前 | `76b3aff` | 当前方法权威 |
| `docs/08_ENGINEERING_STAGES_AND_ACCEPTANCE_GATES.md` | 阶段和验收门 | V1 为低层 Idea MVP，V1-GATE 后续判定 | `76b3aff` | 当前阶段权威 |
| `docs/09_TIERED_PUBLICATION_EXPERIMENT_MATRIX.md` | 论文级实验矩阵 | 论文级工作后置 | `76b3aff` | 当前实验分层权威 |
| `docs/10_IDEA_FIRST_VALIDATION_PLAN.md` | Idea-first 路线计划 | V1-3 计划存在但未执行 | `76b3aff` | 计划权威，不是已完成证据 |

`README.md` 虽被列为项目入口，但仍写有“当前唯一任务为 R0-1”和旧 APG/PPO 核心问题；它自己要求冲突时以 `docs/07`–`docs/09` 为准，因此不覆盖上述 P0 状态。

## P1：重要证据

### R0、V1-1 与历史 V1-2

| 路径组 | 用途 | 状态 | 最近修改 commit | 权威性/过时性 |
|---|---|---|---|---|
| `artifacts/r0_1_anchor_admissibility/{CODE_AUDIT,DERIVATION,R0_1R_GIT_AUDIT,R0_1R_TEST_SUMMARY,REGRESSION_SUMMARY,REVIEW_MATH_CONTRACT,TEST_SUMMARY}.md` | Anchor 可采纳性及回归 | 历史 R0 证据 | 各自历史提交 | R0 证据；非 V1-2R 当前状态 |
| `artifacts/r0_2_search_contract/{SEARCH_GRAPH_AUDIT,SEARCH_GRAPH_CONTRACT,REGRESSION_SUMMARY,TEST_SUMMARY,TIME_AND_BUDGET_CONTRACT}.md` | 搜索图、预算、状态合同 | R0-2 `PASS` 历史证据 | 历史提交 | R0 合同证据 |
| `artifacts/v1_1_focal_controls/{ANCHOR_SEARCH_AUDIT,FOCAL_CONTRACT,FOCAL_STRATEGY_CONTRACT,REGRESSION_SUMMARY,TEST_SUMMARY}.md` | V1-1 无学习 FOCAL 控制组 | `PASS` 自报 | 历史 V1-1 提交 | V1-1 证据 |
| `artifacts/v1_2_continuation_dataset/review/V1_2_FULL_REVIEW.md` | 旧 V1-2/V1-2E 全审计 | 历史数据有混预算等限制 | `03f3c90` | 历史背景；不得当作 V1-2R 正式数据 |
| `artifacts/v1_2_continuation_dataset/{DATA_CONTRACT,LABEL_CLASS_CONTRACT,SAMPLING_CONTRACT,SPLIT_AND_LEAKAGE_CONTRACT,CACHE_CONTRACT,CONTINUATION_SEARCH_AUDIT,BUDGET_ESCALATION_CONTRACT,REGRESSION_SUMMARY,TEST_SUMMARY}.md` | 旧 V1-2 合同和审计 | 被 V1-2R 新输出替代/保留历史 | 历史提交 | 过时或历史对照 |

### V1-2R

| 文件 | 用途 | 当前状态 | 最近修改 commit | 权威性/冲突 |
|---|---|---|---|---|
| `artifacts/v1_2r_continuation_dataset/V1_2R_REPAIR_REPORT.md` | 修复摘要 | 自报修复后重新生成 | `090d52c` | 重要，但自报 hash 与正式行级 hash 不一致 |
| `artifacts/v1_2r_continuation_dataset/TERMINATION_STATE_MACHINE.md` | 终止事实到标签映射 | 明确定义 A/E 和 censor | `090d52c` | 与代码/测试一致 |
| `artifacts/v1_2r_continuation_dataset/LABEL_CONTRACT_V2.md` | 标签合同 | `continuation-label-v2` | `090d52c` | 与代码一致；行级不存显式 proof boolean |
| `artifacts/v1_2r_continuation_dataset/PILOT_CONTRACT.md` | Pilot 预算规则 | 四档、20 个 train-only 任务 | `090d52c` | 与 Pilot 结果一致 |
| `artifacts/v1_2r_continuation_dataset/pilot/PILOT_BUDGET_DECISION.md` | 预算选择摘要 | 选择 30000 | `090d52c` | 重要；仅摘要，无原始逐任务日志 |
| `artifacts/v1_2r_continuation_dataset/audit/AUDIT_SUMMARY.md` | 审计摘要 | 3222 行、泄漏 0、spot-check 0 | `090d52c` | 自称机器文件权威，但其中 config hash 与机器文件冲突 |
| `artifacts/v1_2r_continuation_dataset/{TEST_SUMMARY,REGRESSION_SUMMARY}.md` | 定向/全量测试摘要 | 13 passed；566 passed、7 skipped | `537f8ef` | 有日志摘要，缺原始跳过/警告详情 |
| `artifacts/v1_2r_continuation_dataset/OLD_DATA_CONTAMINATION_AUDIT.md` | 旧目录隔离说明 | 旧目录保留，V1-2R 写入新目录 | `090d52c` | 与目录和 Git 历史相符 |

## P2：历史背景、计划或低决策权文件

以下文件已纳入递归清单，但不覆盖 P0/P1：

- `docs/01_MVP_RESEARCH_PLAN.md`、`docs/02_OPEN_SOURCE_REUSE_MAP.md`、`docs/03_EXPERIMENT_PROTOCOL.md`、`docs/04_ARCHITECTURE_AND_INTERFACES.md`、`docs/05_RISK_AND_DECISION_GATES.md`、`docs/06_LITERATURE_TOPIC_SELECTION_AND_DRAFT.md`：旧 MVP、接口、风险和文献规划；其中 `docs/06` 是未跟踪用户文件。
- `artifacts/t000/notes.md`、`t001/notes.md`、`t002/probe_summary.md`、`t100/notes.md`–`t108/notes.md`、`t107/demo/summary.md`、`t108/scenarios/summary.md`：早期任务记录。
- `artifacts/t200/notes.md`–`t205/notes.md`、`artifacts/t204/taskset_summary.md`、`artifacts/t204/oracle/oracle_summary.md`、`artifacts/t205/summaries/final_report.md`、`artifacts/t205_repair/initial_failure_summary.md`、`artifacts/t206/README.md`、`artifacts/t206/apg_ppo_comparison.md`：旧 APG/PPO 训练和历史质量证据；不能证明当前 V1-2R 或核心 Idea。
- `artifacts/reproduction/apg/notes.md`、`artifacts/reproduction/eecbs/notes.md`、`artifacts/reproduction/kinodynamic/notes.md`：外部复现背景。
- `references/REFERENCES.md`、`项目全局速览.md`、`学习总纲与进度表.md`、`学习记录模板.md`、`AI导师提示词.md`：参考、学习或用户个人材料，后四项为未跟踪文件。

## P3：第三方或低相关

本次索引命令已排除 `third_party/**`、`.venv/**`、构建缓存；未将第三方 README 当作项目状态权威文件。

## 核心冲突摘要

1. `TASKS.md`、`PROJECT_STATUS.md` 自报 V1-2R `PASS`，但底层 freeze/hash 证据存在 `f1c8ca…` 与正式行级 `2a7317…` 不一致。
2. `README.md` 仍保留 R0-1 当前任务和旧 APG/PPO 问题；P0 的 `docs/07`–`docs/10`、`TASKS.md` 顶部和 `PROJECT_STATUS.md` 顶部采用 Idea-first 新战略。
3. `PROJECT_STATUS.md` 后部明确标为历史，但仍包含旧“当前 Gate/下一项任务”文字，阅读时必须按顶部权威段落解释。
