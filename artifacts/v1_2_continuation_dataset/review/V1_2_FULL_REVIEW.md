# V1-2E 完整证据复核报告

审计基线 HEAD：`b4f1cab7ba8c2955a2ba8975a70a38f186ca9b0d`；审计产物提交：`8b5bd9f`。

## 1. 最终状态

`V1-2_REOPEN_REQUIRED`

原因不是样本总量、split 泄漏或文件哈希错误，而是严格标签合同不成立：2,484 个 A 行的原始 `termination_reason` 全部为 `goal_reached`，不是合同要求的 `OPTIMAL_PROVEN`；216 个 E 行全部为 `open_exhausted`，不是合同要求的 `INFEASIBLE_PROVEN`。另有中间 chunk 预算混杂，无法完成干净的原始基线字节重建。

## 2. Git

- 当前审计基线 HEAD：`b4f1cab7ba8c2955a2ba8975a70a38f186ca9b0d`；最终工作 HEAD 为审计产物提交 `8b5bd9f`。
- 三个被要求核验的提交连续：`eb020ce` → `362bba3` → `b4f1cab`。
- 父提交：`eb020ce` 的父为 `9bfde8b`；`362bba3` 的父为 `eb020ce`；`b4f1cab` 的父为 `362bba3`。
- 工作区：跟踪文件干净；存在六个用户原有未跟踪文件，未被加入提交。
- 详细范围见 `COMMIT_SCOPE_AUDIT.json`。

## 3. 原始文件

七个必需数据文件均真实存在、被 Git 跟踪，且三份 JSONL 的 SHA-256 与 `dataset_hashes.json` 一致。大小、行数和路径见 `RAW_FILE_INVENTORY.json`。

## 4. 任务数量

Pilot=20；Train=180；Validation=60；Frozen Test=120。正式样本为 Train=1611、Validation=537、Test=1074，总数=3222，和式成立。

## 5. 样本数量

`1611 + 537 + 1074 = 3222`，与 manifest、原始 JSONL 行数和 dataset statistics 一致。

## 6. 标签分布

| Split | A | B | C | D | E | Total |
|---|---:|---:|---:|---:|---:|---:|
| Train | 1242 | 0 | 0 | 261 | 108 | 1611 |
| Validation | 414 | 0 | 0 | 87 | 36 | 537 |
| Test | 828 | 0 | 0 | 174 | 72 | 1074 |
| Total | 2484 | 0 | 0 | 522 | 216 | 3222 |

A+B=77.095%，A=77.095%，D=16.201%，E=6.704%。B/C=0 的真实原因是 continuation expert 没有向分类器提供 incumbent/lower-bound 路径，因此只产生 A/D/E；这属于覆盖限制。

## 7. 846 条 D 升级

初始 D=846；选择重跑=846；实际重跑=846；D→A=324；D→B/C/E=0；仍为 D=522；未重跑 D=0。数量守恒成立。升级摘要和最终行的 `budget_escalated_from=3000` 均支持该数字。

但旧的完整 3,000-budget 基线没有单独保留；四个中间 chunk 已被一次中止的 30,000-budget 重跑覆盖。因此无法从干净基线文件做完整字节级 D 升级重建，见 `D_UPGRADE_ACCOUNTING.json`。

## 8. Pilot

实际三档为 3,000、10,000、30,000，而任务卡原计划为 5,000、20,000、50,000。实际 Pilot 每档 60 个样本，均来自 train-only 的 20 个任务，每个 APG family 5 个任务；30,000 是实际三档中最小通过档。P90 expansions、incumbent 命中率、cache 命中率、开始/结束时间和逐命令退出码未记录，见 `PILOT_BUDGET_REVIEW.json`。

## 9. Frozen Test

Frozen Test=120，manifest 中的 test task ID 与最终 test JSONL 一致；Pilot 与 test 交集=0，Pilot 明确标记未使用 test。没有 test contamination 的证据。但 manifest 创建在 Pilot 后的证据提交中，缺少带时间戳的“Pilot 前锁定”文件，因此“先锁定再 Pilot”无法完全证明。

## 10. 泄漏

Train–Validation、Train–Test、Validation–Test 的 effective-state hash 交集均为 0；task hash 交集也均为 0。map hash 和 constraint hash 各有 1 个跨 split 交集，Train–Test 物理起始状态有 9 个交集，goal state 交集为 0。它们来自复用冻结 APG 地图/约束和根状态，不构成有效状态泄漏，但限制跨地图泛化解释。

## 11. 重复

sample ID 重复=0；全局 effective-state hash 重复=0；各 split 内 effective-state 重复均为 0。source-only、node-ID-only、目标节点重复未以独立字段记录，详见 `DUPLICATE_RECOMPUTED.json`。

## 12. 分布

来源总量：Anchor=648、FIFO=648、Random=648、Geometry=648、ConstraintRisk=630。地图族：Open=1602、Narrow Passage=810、Random Clutter=810；有约束=1620，无约束=1602。详细 split 分布见 `SOURCE_DISTRIBUTION.json`。

## 13. 标签抽查

独立分层抽查 120 条，覆盖三个 split、A/D/E、三类地图、有/无约束和五类 source；D/E 没有伪造 J 或 bound，A 残差负值=0。另独立重跑 20 条 A continuation，20/20 成功、20/20 有 trajectory、20/20 到达目标，但原始终止原因仍为 `goal_reached`。严格状态 token 检查为 A 错误=2484、E 错误=216，见 `LABEL_SPOTCHECK.json`。

## 14. 缓存

正式 cache entries=846、hits=0。受控复用测试通过：同一有效状态由 Anchor 和 FOCAL-Random 请求时，第一次 miss、第二次 hit、key 相同、返回字段相同、实际 continuation 调用 1 次。结论为 `CACHE_FUNCTIONAL_BUT_NO_NATURAL_REUSE`，不是统计 bug 或实现失败。

## 15. 可复现性

manifest task-set hash 原值与重建值一致；Frozen Test ID 与最终 test 一致；最终 JSONL 哈希与 manifest 一致。既有固定子集报告声称字节稳定，但本次无法完成从干净基础 chunk 到最终 JSONL 的完整字节重建，因为 chunk 目录预算混杂。因此可复现性证据为部分成立，不足以支持无条件 PASS。

## 16. 测试与命令

- 当前 HEAD 全量测试：`python -m pytest -q`，退出码 0，`557 passed, 7 skipped`，时间 `21:28:29.978`–`21:31:37.431`。
- 当前 HEAD compileall：退出码 0，时间 `21:31:46.714`–`21:31:47.308`。
- 历史 Pilot、正式分块和 finalize 日志缺少逐命令开始时间、结束时间和退出码；不能补写。完整缺口见 `COMMAND_AND_TEST_REVIEW.json`。

## 17. Commit 范围

三个提交均为连续历史。`eb020ce` 包含 continuation 实现、数据生成器、搜索扩展节点审计字段和测试；`362bba3` 包含状态文档、数据、manifest、日志和审计；`b4f1cab` 包含缓存证据聚合、幂等 finalize、测试和元数据。未修改动力学、原始 APG、CBS、学习模型或用户原有文件。

## 18. 修改文件

本次 V1-2E 只新增本 `review/` 目录，并更新 `TASKS.md`、`PROJECT_STATUS.md` 的复核状态；不修改搜索、标签、正式数据或核心算法。

## 19. 证据

本目录包含：`RAW_FILE_INVENTORY.json`、`COMMIT_SCOPE_AUDIT.json`、`TASK_AND_SAMPLE_COUNTS.json`、`LABEL_DISTRIBUTION_BY_SPLIT.json`、`D_UPGRADE_ACCOUNTING.json`、`PILOT_BUDGET_REVIEW.json`、`FROZEN_TEST_ISOLATION.json`、`LEAKAGE_RECOMPUTED.json`、`DUPLICATE_RECOMPUTED.json`、`SOURCE_DISTRIBUTION.json`、`LABEL_SPOTCHECK.json`、`CACHE_REVIEW.json`、`CACHE_CONTROLLED_REUSE_TEST.json`、`REPRODUCIBILITY_REVIEW.json`、`COMMAND_AND_TEST_REVIEW.json` 和本报告。

## 20. V1-3 是否解锁

`NO`。V1-3 必须保持 `BLOCKED_BY_V1_2_REVIEW`。

## 21. 限制与风险

1. A/E 原始终止状态 token 与 V1-2E 合同不一致，属于必须修复的标签证据问题。
2. 中间 chunk 目录混合 3,000/30,000 budget，缺少干净旧基线字节证据。
3. Pilot 实际预算与任务卡原三档不同，且缺少若干性能字段和时间/退出码日志。
4. Frozen Test 未有带时间戳的 Pilot 前锁定证据。
5. B/C 未被 pipeline 生成；正式缓存无自然 hit。
6. APG 地图/约束实例跨 split 复用，限制泛化结论。

## 22. 下一步

先修复或正式解释 A/E 终止状态合同并重新冻结可审计证据；同时补齐干净基础数据、Pilot 时间/退出码和 Frozen Test 预锁定记录。等待高级 AI 复核，未经授权不得执行 V1-3。
