# DiffGuide-CBS 权威状态同步报告

审计开始时间：`2026-07-23T08:17:01.5179406+08:00`  
仓库：`D:/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter`  
审计范围：只读读取核心 Markdown、V1-2R 代码/测试/JSON/JSONL、Git 和进程现场；不启动实验，不修改既有项目文件。

## 1. 执行摘要

仓库当前位于 `main` 的 V1-2R 冻结提交 `537f8ef`。R0、V1-1 和 V1-2R 的修复、Pilot、正式数据和多数结构审计证据已经存在；V1-3 仍锁定。正式 JSONL 内部核验出 3222 行、单一预算 30000、单一行级 config hash `2a7317…`、单一合同和单一 oracle commit，泄漏与重复键审计为 0。可信度不能写成无条件 PASS：冻结 manifest/Pilot freeze/审计摘要记录的 config hash 为 `f1c8ca…`，与正式行级 provenance 冲突；proof boolean 未逐行持久化，完整并行重建和原始 pytest 明细也缺失。数据可评估为 `DATA_READY_WITH_LIMITATIONS`，但这不等于核心 Idea 已验证，也不代表已授权训练。

## 2. 当前仓库状态

- 初始 HEAD 与当前 HEAD 均为 `537f8ef73e6e0226b7a67c85bb43bd8be725c801`；本次审计没有改变 HEAD。
- 分支为 `main`；`git remote -v` 无输出。
- 审计开始时没有 modified 或 staged 文件；工作区因 6 个用户原有未跟踪文件而为 `DIRTY`。同步目录下的 4 个新 Markdown 是本任务允许的新增输出。
- 未发现项目相关 Python、pytest、V1-2 数据生成器或后台 shell 进程。
- Python 解释器为 `.venv/Scripts/python.exe`，Python 3.13.9；OS 为 Windows NT 10.0.19045.0。
- 三个 V1-2R 提交 `7917117`、`090d52c`、`537f8ef` 均可达；当前 HEAD 是第三个。

## 3. 已完成阶段

| 阶段 | 文档自报状态 | 证据支持状态 | 关键提交/文件 |
|---|---|---|---|
| R0 | `PASS` | 已有 Anchor、搜索图、预算和回归证据支持 | `artifacts/r0_1_anchor_admissibility/`、`artifacts/r0_2_search_contract/` |
| PLAN-REV-1 | 当前冻结合同与 Idea-first 路线 | 文档一致，但属于路线合同，不是 Idea 成功证据 | `docs/07`–`docs/10`、`76b3aff` |
| V1-1 | `PASS` | 最小无学习 FOCAL 控制组及测试证据存在 | `1d647f3`、`artifacts/v1_1_focal_controls/` |
| V1-2 | `PASS`（现状态文档） | 旧数据审计明确有混预算/历史限制；不能把旧 PASS 当当前正式数据事实 | `artifacts/v1_2_continuation_dataset/` |
| V1-2E | 历史 reopen/audit 阶段 | 旧全审计报告存在，结论是历史限制已暴露 | `8b5bd9f`、`03f3c90`、`V1_2_FULL_REVIEW.md` |
| V1-2R | `PASS`（Agent/状态文档） | `PARTIALLY_CONFIRMED`：正式行内部证据强，但 freeze hash 等关键链路有冲突 | `7917117`、`090d52c`、`537f8ef` |

## 4. V1-2R 核心证据

### 4.1 终止证明与标签

代码位置：`src/diffguide_cbs/search/motion_primitive_astar.py` 和 `src/diffguide_cbs/continuation/core.py`。

- A 类由 `ContinuationExpert` 的受控分类产生，要求 `result.optimality_proven`、成功、目标节点已安全弹出且有解代价；当前 Anchor、权重 1 的 safe goal pop 才会设置 `optimality_proven=True`，并记录 `proof_open_lower_bound`。
- stale 节点在 Anchor/Focal 处理时按当前 label 校验；Focal 会清理 stale id，普通 pop 也再次检查当前 label。`finish()` 从仍为 current 且未 CLOSED 的 OPEN 节点计算有效 `open_lower_bound`。
- expansion budget、wall-clock timeout 和外部未证明停止不会设置 A；测试 `test_goal_is_optimal_only_after_safe_anchor_pop`、`test_budget_and_wall_clock_never_emit_infeasible_proof` 覆盖预算/目标弹出边界。
- E 类由 `open_exhausted=True` 且 `infeasibility_proven=True` 产生；分类器还要求失败、无 incumbent。有限搜索图 OPEN 完全耗尽时进入该分支。测试 `test_finite_open_exhaustion_emits_infeasible_proof` 覆盖该条件。
- 预算/墙钟停止被映射为 `CENSORED_MAX_EXPANSIONS`/`CENSORED_WALL_CLOCK`，允许 B/C/D，不允许 E。
- 数据行持久化 `termination_reason`、incumbent、OPEN 下界和标签，但没有逐行 `optimality_proven`/`infeasibility_proven` 布尔字段；因此代码和测试证明了分类路径，行级原始 proof fact 仍不能独立复核。

### 4.2 Pilot 四档与冻结

`pilot/PILOT_RESULTS.json` 和 `pilot/PILOT_COMMANDS.log` 记录四档 train-only Pilot：

| budget | tasks/samples | A | B | C | D | E | A+B | A | D | incumbent 命中 | 平均 expansions | 平均 runtime(s) | collision / constraint checks |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 3000 | 20/60 | 41 | 0 | 0 | 17 | 2 | 68.33% | 68.33% | 28.33% | 68.33% | 943.20 | 1.0271 | 4714.53 / 3041.07 |
| 10000 | 20/60 | 41 | 0 | 0 | 17 | 2 | 68.33% | 68.33% | 28.33% | 68.33% | 2926.53 | 3.0805 | 14631.20 / 9361.48 |
| 30000 | 20/60 | 45 | 11 | 0 | 2 | 2 | 93.33% | 75.00% | 3.33% | 93.33% | 7707.15 | 8.2576 | 38534.77 / 24813.52 |
| 50000 | 20/60 | 58 | 0 | 0 | 0 | 2 | 96.67% | 96.67% | 0.00% | 96.67% | 8568.12 | 9.1483 | 42839.88 / 27839.40 |

生成器代码对每个预算显式调用 `ContinuationBudget(budget_value)`。选择规则为最小预算满足 A+B≥70%、A≥25%、D≤30%，validation/test read 均为 false。Frozen Test manifest 时间为 `2026-07-22T14:41:12Z`，Pilot freeze 时间为 `2026-07-22T15:02:47Z`，正式生成起始时间为 `2026-07-22T15:02:47Z`，形式上先锁定再正式生成。存在汇总证据，不存在完整逐任务 Pilot 原始日志。

### 4.3 正式数据 provenance

实际 JSONL 统计如下：

| 字段 | 唯一值及记录数 |
|---|---|
| `continuation_budget` | `30000:3222` |
| `generator_config_hash` | `2a7317b0929a59078f497aa41e6337b3eaf27720c14de87d8a875bb9036f4f09:3222` |
| `label_contract_version` | `continuation-label-v2:3222` |
| `oracle_commit` | `791711722303ca8cc82cc82f0f020e58f0b49685:3222` |

由此，正式行内部的混预算、混行级配置、混标签合同、混 oracle commit 均为 0。实际文件 hash 与 `dataset/dataset_hashes.json` 全部匹配。

但是，`FROZEN_MVP_TEST_MANIFEST_V2.json`、`PILOT_BUDGET_FREEZE.json`、`audit/AUDIT_SUMMARY.md` 和 `V1_2R_REPAIR_REPORT.md` 记录另一 hash：`f1c8ca2951310a06dbe7e45442122ead8a7d9e79dd4327c70c62ee95157bc793`。`dataset/dataset_manifest.json` 没有保存 generator hash，无法消除这一冲突。因此“正式行单一 provenance”成立；“冻结锁、Pilot、正式数据同一 generator config”只能部分确认。

旧 `artifacts/v1_2_continuation_dataset/` 未被 V1-2R 原地修复；新数据写入独立目录。旧目录报告的混预算和旧 A/E reason token 属于历史限制。不能仅凭新 manifest 断言旧 chunk 从未被内容复用；可见证据支持新目录独立生成，但没有更强的全量内容来源证明。

### 4.4 数据规模、分布和标签

- 任务数：train/validation/frozen test=`180/60/120`。
- 样本数：train/validation/test=`1611/537/1074`，总计 `3222`；这些是样本数，不是任务数。每个任务实际 8–9 行。
- 标签：A/B/C/D/E=`2484/342/0/180/216`；A+B=`87.71%`，A=`77.09%`，D=`5.59%`，E=`6.70%`。
- 终止原因：`OPTIMAL_PROVEN=2484`、`CENSORED_MAX_EXPANSIONS=522`、`INFEASIBLE_PROVEN=216`；没有观测到 wall-clock censor。
- 地图族：Open/Random Clutter/Narrow Passage=`1602/810/810`。
- 有约束/无约束=`1620/1602`。
- 来源策略：Anchor/FOCAL-FIFO/FOCAL-Random/FOCAL-Geometry/FOCAL-ConstraintRisk=`648/648/648/648/630`。
- sampling layers 总计：`middle_depth=1782`、`near_obstacle=1620`、`position_and_velocity_both_wrong=2286`、`deep_search=720`、`near_start=720`、`near_focal_boundary=864`、`near_constraint=360`。这些是多标签计数，不应相加当作样本数。
- “目标节点比例”未以一个独立同名字段在审计摘要中保存；源节点字段存在，不能凭此摘要补写比例。

### 4.5 隔离、重复和 Frozen Test

train/validation/test 的 sample ID、effective state hash、task hash、task ID 交集均为 0；map hash 交集各为 1，表示共享地图内容，不表示状态泄漏。全局 duplicate sample ID、effective state、target node 均为 0。只改变 source method 或 node ID 的伪重复，在定义的 effective-state/target-node 审计中未发现；没有单独的 task-group 报告文件，但实际每个 split task hash 集合交集为 0。

Frozen Test 有以下直接证据：manifest 在 Pilot 前建立；Pilot 任务来自 train-only 20 个任务；选择规则中 `validation_read=false`、`test_read=false`；隔离报告中 `locked_before_pilot=true`，三类选择 flag 为 true。由此可支持它未参与预算、采样、标签合同选择。对地图难度调整、调试失败案例等所有决策，没有完整全过程操作日志，所以不能写成 `FULLY_PROVEN`。

### 4.6 标签独立抽查

分层抽查 `150/150`，A/B/D/E=`103/24/13/10`；classification errors=`0`，schema errors=`[]`。没有单独字段记录绕缓存独立重跑数量；因此绕缓存重跑数记为 `NOT_FOUND`，不能把 150 抽查数解释成 150 次绕缓存重跑。路径合法性错误和独立重跑不一致没有独立统计字段，当前只能从分类/schema 结果确认 0，而不能宣称完成专门的独立重跑审计。B/C 为 0 的抽查计数是样本结果，不是合同禁止 B/C；正式全量 B=342、C=0。

### 4.7 缓存

正式数据 `cache_entries=3222`、`cache_hits=0`。这与每个有效状态/来源请求通常只计算一次、没有相同有效查询自然重复相符，不是命中率统计 bug 的充分证据。`tests/data/test_cache_controlled_reuse.py` 受控验证同一有效 query 可复用、改变 constraint hash 不复用；缓存 key 排除 provenance。没有正式数据绕缓存再生成的全量对照，也没有在同步任务中补跑。

### 4.8 可复现性

| 项目 | 结论 | 证据 |
|---|---|---|
| task manifest 重建 | PASS（有固定 manifest/hash） | `FROZEN_MVP_TEST_MANIFEST_V2.json`、dataset manifest |
| dataset manifest 与文件 hash | PASS | 三个 JSONL SHA-256 实际重算匹配 |
| 固定 10% JSONL 字节重建 | PASS | train/validation/test=161/54/107，hash 相同 |
| SHA-256 | PASS | `dataset/dataset_hashes.json` |
| 串行/并行排序 | PARTIAL | `parallel_order_independent=true`，但文件声明这是 fixed-subset/order-independence evidence |
| 串行/并行全正式最终 hash | NOT_RUN/NOT_FOUND | 没有完整独立并行正式重建结果 |
| sample ID 执行顺序依赖 | PARTIAL | 固定子集顺序独立性有证据；没有全量独立排列实验 |

### 4.9 测试

保存的命令摘要包含：正式生成命令 `python scripts/run_v1_2_continuation_dataset.py --formal-only ...`，exit code 0，运行约 20391.99 秒；Pilot 约 1295.77 秒；定向 V1-2R contract/evidence/cache 测试 `13 passed`；全量 `.venv\Scripts\python.exe -m pytest -q` 摘要为 `566 passed, 7 skipped`、167.72 秒；compileall 记为 passed。代码中可见 skipped 主要是 CUDA availability 条件测试，另有 artifact 不存在时的 skip，但保存的全量原始日志未列出实际 7 个测试名称、warning 或启动时 commit，因此这些细节为 `NOT_FOUND`。不能把摘要升级为“原始全量日志已确认”。

## 5. V1-2R 证据矩阵

| 审查项 | Agent 自报 | 本地证据 | 结论 |
|---|---|---|---|
| A 类证明 | PASS | 代码显式 proof flag、safe goal pop 测试、行级 reason 全为 `OPTIMAL_PROVEN` | `PARTIALLY_CONFIRMED` |
| E 类证明 | PASS | 有限 OPEN 耗尽测试、行级 reason 与无 incumbent 结果一致 | `PARTIALLY_CONFIRMED` |
| Pilot 四档 | PASS | 四档 JSON 汇总、代码传入四档预算、命令日志 | `PARTIALLY_CONFIRMED` |
| 单一 budget | PASS | 3222 行均为 30000；manifest selected budget=30000 | `CONFIRMED` |
| 单一 config | PASS | 正式行均为 `2a7317…`；freeze 文件为 `f1c8ca…` | `PARTIALLY_CONFIRMED` |
| Frozen Test 隔离 | PASS | lock 时间、train-only Pilot、flags、交集 0 | `PARTIALLY_CONFIRMED` |
| 标签抽查 | PASS | 150 条、分类错误 0、schema 错误 0 | `PARTIALLY_CONFIRMED` |
| 缓存 | PASS | 受控 key reuse 单测；正式自然 hit=0 | `PARTIALLY_CONFIRMED` |
| 可复现性 | PASS | 10% 字节重建和顺序独立性；无全量并行 hash | `PARTIALLY_CONFIRMED` |
| 全量测试 | PASS | 保存摘要 566/7、compileall；无原始 skip/warning/commit 现场 | `PARTIALLY_CONFIRMED` |
| Git 清洁 | PASS | 无 modified/staged；六个用户未跟踪文件存在 | `CONFIRMED`（语义为无代码修改，不是工作区无未跟踪文件） |

## 6. 项目文档冲突

| 主题 | 文件 A | 文件 B/实际证据 | 判断 |
|---|---|---|---|
| V1-2 状态 | `TASKS.md`、`PROJECT_STATUS.md` 顶部写 V1-2R `PASS` | 正式行内部强，但 freeze config hash 冲突 | 自报 PASS 不能直接等同完全确认 |
| 旧 V1-2 数据 | 新 `OLD_DATA_CONTAMINATION_AUDIT.md` 说旧目录保留为历史 | 旧 `V1_2_FULL_REVIEW.md` 记录混预算等限制 | 新旧目录应分开解释；旧数据不是当前正式源 |
| V1-3 | `TASKS.md`、`PROJECT_STATUS.md`、`REGRESSION_SUMMARY.md` 写锁定 | `docs/07`–`docs/10` 把 V1/V2 Idea MVP 放在论文工程前 | 一致：V1-3 未解锁；V1-2R 数据不等于 V1-3 完成 |
| 当前路线 | `README.md` 仍保留 R0-1 和 APG/PPO 旧问题 | `docs/07`–`docs/10`、`TASKS.md` 顶部是 Idea-first 新战略 | README 局部过时；新合同优先 |
| 项目完成度 | `PROJECT_STATUS.md` 顶部有约 27%/31% 的叙述 | V1-2R 证据只覆盖数据合同，不覆盖核心 Idea | 完成度是文档自报，不能从本次审计重新计算 |
| 历史下一项 | `PROJECT_STATUS.md` 后部有 R0-1R/T205 等旧“下一项” | 顶部明确标为历史，不覆盖 PLAN-REV-1 | 内容冲突已被文档注释化，但阅读风险仍在 |

## 7. 当前数据是否适合训练

`DATA_READY_WITH_LIMITATIONS`

理由：数据文件可读、hash 可重算、split/task/样本数量明确；正式行内部单预算、单行级 config、单合同、单 oracle commit；泄漏、重复和 150 条标签抽查为 0。限制是冻结与正式行级 generator hash 不一致，行级 proof boolean 未保存，绕缓存独立重跑数量不存在，完整并行正式 hash 未运行，pytest 原始明细不完整。该判断只描述数据证据状态，不授权训练、不代表核心 Idea 成功。

## 8. 核心 Idea 当前证据

- 离线学习：`NOT_EVALUATED`。本次 V1-2R 是 continuation 数据和标签合同，不是 Value 模型训练/比较。
- 在线 FOCAL：`NOT_EVALUATED`。当前证据是非学习控制组和搜索合同，不是在线模型接入。
- 是否优于 Geometry：`NOT_EVALUATED`。
- 是否优于 ConstraintRisk：`NOT_EVALUATED`。
- 是否具有二区迹象：`NOT_EVALUATED`。
- 是否具有一区迹象：`NOT_EVALUATED`。

## 9. 尚未完成或证据不足的事项

- `[IMPORTANT]` 解释并统一 freeze manifest/Pilot freeze 的 `f1c8ca…` 与正式行/Provenance 的 `2a7317…`；本次仅记录，不修复。
- `[IMPORTANT]` 行级没有 `optimality_proven`/`infeasibility_proven` 原始布尔字段，当前只能依靠代码、测试和 controlled reason 间接核验。
- `[IMPORTANT]` 没有完整独立并行正式重建和最终 hash；现有结果是固定子集字节重建及顺序独立性。
- `[IMPORTANT]` 绕缓存独立重跑数量及路径合法性专门统计 `NOT_FOUND`。
- `[IMPORTANT]` 全量 pytest 原始启动 commit、7 个 skipped 名称和 warning 清单 `NOT_FOUND`。
- `[CONFLICT]` README 与 P0 新合同之间仍有 R0-1/旧 APG-PPO 当前路线文字冲突。
- `[CONFLICT]` PROJECT_STATUS 后部历史“当前 Gate/下一项”仍可能被脱离上下文误读。
- `[PAPER_STAGE_ONLY]` V1-2R 没有离线学习、在线 FOCAL、Geometry/ConstraintRisk 性能优越性或期刊等级证据。

## 10. 可供总控选择的路线事实

本节只陈述事实，不选择路线、不发布任务卡：

- 若总控接受“正式行内部一致但 freeze hash 需解释”的限制，现有数据具备继续做小型学习验证的结构基础。
- 若总控要求完整 provenance 闭环，则当前 hash 冲突、runner 绑定、独立并行重建和绕缓存重跑证据仍需单独处理。
- 若总控要求先达到完整论文级审计，则当前测试原始明细、全量并行 hash、独立重跑和逐行 proof fact 仍不足。
- 若总控只讨论核心 Idea，当前证据仍是 `NOT_EVALUATED`；V1-2R 数据质量不能替代学习效果或在线搜索效果。
- V1-3 在当前文档和本次审计范围内保持 `LOCKED`。
