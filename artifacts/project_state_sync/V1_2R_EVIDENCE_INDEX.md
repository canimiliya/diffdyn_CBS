# V1-2R 证据索引

审计依据：当前 HEAD `537f8ef73e6e0226b7a67c85bb43bd8be725c801`、V1-2R 三个提交及实际 JSONL/代码。结论区分“文件自报”和底层证据。

| 审查项 | 证据路径 | 对应 commit | 证据摘要 | 完整度 |
|---|---|---|---|---|
| 终止证明 | `src/diffguide_cbs/search/motion_primitive_astar.py`、`src/diffguide_cbs/continuation/core.py`、`tests/data/test_continuation_termination_proofs.py`、`artifacts/v1_2r_continuation_dataset/TERMINATION_STATE_MACHINE.md` | 代码修复 `7917117`；报告/测试随 `090d52c` | A 需要 Anchor 权重 1 的目标安全弹出和显式 `optimality_proven`；E 需要有限有效 OPEN 耗尽、无 incumbent、`infeasibility_proven`；预算/墙钟只能 censor。自动测试覆盖 safe goal pop、预算、墙钟、有限 OPEN 耗尽。 | 部分：行级只存 controlled reason，不存两个显式 proof boolean |
| Pilot | `pilot/PILOT_RESULTS.json`、`PILOT_TASKS.json`、`PILOT_BUDGET_DECISION.md`、`PILOT_COMMANDS.log`、`PILOT_RESOURCE_REPORT.json`、`PILOT_BUDGET_FREEZE.json` | `090d52c` | 20 个 train-only 任务；预算 3000/10000/30000/50000；最小通过预算 30000；30000 档 A=45、B=11、D=2、E=2，A+B=93.33%、A=75%、D=3.33%；四档均有 expansions/runtime/checks。脚本显式使用 `ContinuationBudget(budget_value)`。 | 部分：有汇总文件，无独立逐任务 Pilot 原始日志；freeze config hash 与 Pilot 结果 hash 冲突 |
| Frozen Test manifest | `FROZEN_MVP_TEST_MANIFEST_V2.json`、`audit/FROZEN_TEST_ISOLATION.json`、`pilot/PILOT_TASKS.json`、生成脚本 | `090d52c` | manifest 时间 `2026-07-22T14:41:12Z`，Pilot 开始 `15:02:47Z`；120 test tasks、20 pilot tasks、交集 0；选择策略声明不读 validation/test。 | 部分：对预算/采样/标签规则有直接证据，对所有调试决策没有独立全过程日志 |
| 数据 manifest | `dataset/dataset_manifest.json`、`dataset/dataset_hashes.json`、`FROZEN_MVP_TEST_MANIFEST_V2.json`、`dataset/FROZEN_MVP_TEST_MANIFEST.json` | `090d52c` | 文件 SHA-256 实际重算匹配；train/validation/test 行数为 1611/537/1074；task counts 为 180/60/120；selected budget=30000。 | 部分：根冻结 manifest 的 generator hash 与正式行级 hash 不同；dataset manifest 未保留 generator hash 字段 |
| 正式 provenance | 3 个 JSONL、`audit/PROVENANCE_AUDIT.json`、`dataset/generation_config.json` | 数据随 `090d52c` | 行级统计：budget `30000:3222`；generator hash `2a7317…:3222`；label contract `continuation-label-v2:3222`；oracle commit `7917117…:3222`。混预算/混行级 config/混合同/混 oracle commit 均为 0。 | 部分：正式行内部一致；与 freeze 文件 `f1c8ca…` 不一致；runner 在生成时的独立 commit 绑定不完整 |
| 数据分布 | `audit/LABEL_DISTRIBUTION.json`、`SOURCE_DISTRIBUTION.json`、`dataset/dataset_statistics.json`、实际 JSONL | `090d52c` | A/B/D/E=2484/342/180/216；C=0；A+B=87.71%、A=77.09%、D=5.59%；地图 Open/Random Clutter/Narrow Passage=1602/810/810；约束有/无=1620/1602；来源策略 Anchor/ConstraintRisk/FIFO/Geometry/Random=648/630/648/648/648。 | 完整 |
| 泄漏与重复 | `audit/LEAKAGE_AUDIT.json`、`DUPLICATE_AUDIT.json` | `090d52c` | split 间 sample/effective-state/task hash 交集均为 0；map hash 交集各为 1，属于共享地图族而非状态泄漏；duplicate sample/effective state/target node 均为 0。 | 完整，针对定义的键 |
| 标签抽查 | `audit/LABEL_SPOTCHECK.json`、`tests/data/test_v1_2r_evidence_contract.py` | `090d52c`/`537f8ef` | 分层抽查 150；A/B/D/E=103/24/13/10；classification errors=0、schema errors=[]。 | 部分：没有记录“绕缓存独立重跑总数”；只能确认 150 条抽查，不可扩展为全量独立重跑 |
| 缓存 | `audit/CACHE_AUDIT.json`、`CACHE_SUMMARY.json`、`tests/data/test_cache_controlled_reuse.py` | `090d52c` | 正式 cache entries=3222、自然 hit=0；受控单测验证相同有效 query 重用、改变约束 hash 不重用，且 key 排除 provenance。 | 部分：没有独立正式数据绕缓存全量重跑；弱标签升级/A 不被覆盖需以单测代码范围解释 |
| 可复现性 | `rebuild/BYTE_REBUILD_HASHES.json`、`rebuild/REPRODUCIBILITY_AUDIT.json`、`rebuild/SERIAL_PARALLEL_COMPARISON.json`、`audit/REPRODUCIBILITY_AUDIT.json` | `090d52c` | 固定 10% 子集 train/validation/test=161/54/107 条，原始/重建字节 hash 相同；固定子集顺序独立性为 true。 | 部分：没有完整正式数据的独立并行最终 hash；serial/parallel 文件明确只是 fixed-subset/order-independence evidence |
| 测试 | `TEST_SUMMARY.md`、`REGRESSION_SUMMARY.md`、`REGRESSION_TEST.log`、`TEST_COMMANDS.log` | `537f8ef` | 定向 V1-2R 测试 13 passed；全量摘要 566 passed、7 skipped、167.72s；compileall passed；正式生成 exit code 0。 | 部分：原始日志没有时间、commit、skip 名称、warning 清单；不能独立证明全量命令在最终 HEAD 启动 |
| Git | `git log`、`git status`、各 commit show | `7917117`、`090d52c`、`537f8ef` | 三提交均可达；当前无 modified/staged 文件，仅 6 个用户原有未跟踪文件（同步文件生成后新增本目录）。 | 完整，限于现场状态 |

## 关键 hash 事实

- `FROZEN_MVP_TEST_MANIFEST_V2.json`、`PILOT_BUDGET_FREEZE.json`、`audit/AUDIT_SUMMARY.md`、`V1_2R_REPAIR_REPORT.md` 记录 `f1c8ca2951310a06dbe7e45442122ead8a7d9e79dd4327c70c62ee95157bc793`。
- Pilot `PILOT_RESULTS.json`、正式 3222 行、`audit/PROVENANCE_AUDIT.json`、`audit/REPRODUCIBILITY_AUDIT.json` 记录 `2a7317b0929a59078f497aa41e6337b3eaf27720c14de87d8a875bb9036f4f09`。
- 因此“正式行内部单一 config”可以确认；“冻结 manifest 与正式数据完全同一 config”不能确认。
