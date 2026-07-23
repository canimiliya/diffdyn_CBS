# TASKS：按顺序执行，不得跳跃

状态约定：`[x]` 表示完成；`[-]` 表示被后续冻结合同取代、未执行且不代表完成；`[ ]` 表示待执行。研究方法和任务顺序以 `docs/07_FROZEN_RESEARCH_CONTRACT_V1.md`、`docs/08_ENGINEERING_STAGES_AND_ACCEPTANCE_GATES.md` 和 `docs/09_TIERED_PUBLICATION_EXPERIMENT_MATRIX.md` 为准。

## 当前权威执行队列

当前没有已授权的执行任务。不得自行启动 V1-3、V1-MVP、离线 Value-only、在线 FOCAL、CBS、多机器人或论文规模实验；必须等待高级总控发布新的唯一任务卡。

当前状态入口：`docs/11_CURRENT_PROJECT_STATE_AND_NEXT_GATE.md`
同步证据：`artifacts/project_state_sync/DIFFGUIDE_CBS_AUTHORITATIVE_SYNC.md`

## Gate G0：项目与第三方代码初始化

- [x] T000 建立 Git 仓库、Python 虚拟环境、pytest 和基础目录。
- [x] T001 执行 `scripts/bootstrap_third_party.sh`。
- [x] T002 记录第三方 commit、许可证和可运行状态。
- [x] T003 复现 EECBS 官方 `random-32-32-20` 小实例。
- [x] T004 复现 APG 官方 CartPole 训练或最小前向/反向示例。
- [x] T005 尝试复现 db-CBS；若依赖过重，至少复现 db-LaCAM 的一个 2D 示例。

**通过条件：**三类项目中至少 EECBS、APG 和一个 kinodynamic planner 可以运行并保存原始日志。

## Gate G1：无学习的单机器人动力学搜索

- [x] T100 定义 `State2D`、`Control2D`、`Trajectory` 数据结构。
- [x] T101 实现可微二维双积分器 `DifferentiableDoubleIntegrator`。
- [x] T102 实现速度、加速度边界测试。
- [x] T103 实现圆盘机器人与栅格障碍的 SDF/距离查询。
- [x] T104 实现静态连续碰撞检测。
- [x] T105 实现机器人轨迹与时空约束的连续碰撞检测。
- [x] T106 生成固定运动原语库。
- [x] T107 实现无学习 motion-primitive A*。
- [x] T108 在无障碍、单障碍、窄通道、时间禁区四类场景通过。

**通过条件：**固定种子下，单机器人能够在动力学约束和时空禁区下稳定重规划；失败时有明确原因，不出现 NaN 或穿墙。

## Gate G2：可微分动力学 APG 策略

- [x] T200 定义策略观察和动作。
- [x] T201 实现 APG rollout，不接搜索器。
- [x] T202 实现目标、障碍、动态机器人、控制、平滑和边界损失。
- [x] T203 实现短视界 curriculum 和梯度裁剪。
- [x] T204 建立训练、验证、测试任务集。
- [x] T205 训练 APG，确认损失下降且测试成功率高于随机控制。
- [x] T206 建立 PPO 同构环境与同规模网络。
- [-] T207 完成 APG vs PPO 的低层候选质量比较。`SUPERSEDED_BY_FROZEN_CONTRACT_V1`；未执行，不代表完成，APG/PPO 保留为历史基线。

**通过条件：**APG 在至少一类高冲突任务上，相比 PPO 或随机策略具有统计显著的候选可行率、收敛速度或约束违反优势。

## 历史 Gate G3：旧学习引导低层搜索（已由冻结合同 v1 取代）

- [-] T300 定义 APG 对运动原语的评分函数。
- [-] T301 将 APG 排序接入 motion-primitive A*，不剪枝。
- [-] T302 接入 PPO 排序版本。
- [-] T303 实现完整 fallback 和 fallback 统计。
- [-] T304 完成固定启发式 / PPO / APG / 随机排序比较。
- [-] T305 验证所有排序模式搜索空间相同。

**通过条件：**APG 引导相对无学习搜索，在不明显降低成功率和不明显恶化代价的前提下，降低扩展数或规划时间。

## 历史 Gate G4：旧多机器人 CBS-lite / ECBS-lite（已由冻结合同 v1 取代）

- [-] T400 实现 CT 节点、约束表、路径集合和代价。
- [-] T401 实现连续机器人间冲突检测和最早冲突提取。
- [-] T402 实现冲突分支：分别约束机器人 i 和 j。
- [-] T403 接入无学习低层搜索，完成 2/4/8 机器人场景。
- [-] T404 接入 APG 引导版本。
- [-] T405 可选：实现 FOCAL，形成 ECBS-lite；先不宣称 EECBS 完整理论保证。
- [-] T406 输出连续动画、轨迹和性能日志。

**通过条件：**固定测试集上，多机器人轨迹经独立连续碰撞验证后碰撞率为 0；APG 引导有端到端收益。

## 历史 Gate G5：旧强基线与 Idea 判定（已由冻结合同 v1 取代）

- [-] T500 跑原始 db-CBS 可支持的共同场景。
- [-] T501 跑 db-LaCAM 可支持的共同场景。
- [-] T502 跑 EECBS 离散参考实验。
- [-] T503 完成主表、低层表、消融表和失败案例表。
- [-] T504 按旧 `docs/05_RISK_AND_DECISION_GATES.md` 做 Go/No-Go 判定。

**通过条件：**给出诚实结论：Idea 有效、局部有效、无效，三者必须选择一个，不允许模糊描述。

## Frozen Contract v1：当前研究路线

- [x] R0-1 修复并验证目标容差下 anchor 启发式的可采纳性。状态：`PASS`；R0-1R 已独立复核真实动力学、单步有效界、扩展 Oracle、全图可采纳性和回归证据。

**唯一通过条件：**完成启发式推导、目标容差修复、小型有限图穷举、自动测试和反例报告；在此之前不得实现学习 FOCAL、非负残差或有界次优性声明。
## R0-2 status: PASS

R0-2 freezes the finite search graph, state key, fixed edge cost, H_plan/resource budgets, terminal wait, hard constraints, duplicate/stale/CLOSED/reopen, C_path, and scale contracts. FOCAL, CBS, learning, dynamics, and primitive design remain out of scope.
## PLAN-REV-1 权威执行队列

- R0 总体：`PASS`；R0-1、R0-1R、R0-2 均保持 `PASS`。
- 论文规模任务：`BLOCKED_BY_IDEA_MVP`，须等待 V1/V2 MVP Gate；不得从 R0 直接进入论文规模工程。
- V1-1：`PASS`；正确性、复现、参考实现、四个控制组和回归证据已完成。
- V1-2R：`PASS_WITH_LIMITATION`；终止证明修复、四档 train-only Pilot、Frozen Test manifest 和正式数据证据已保存，但 config hash、逐行 proof fact、缓存独立重跑和完整重建对照仍有限制。V1-3 仍锁定。
- 旧 R1-R9、T207 和 T300-T504 只作为历史任务或阶段映射保留，当前没有其他待执行任务。

## V1-1 status: PASS

V1-1 已实现 Anchor-compatible FOCAL、FOCAL-FIFO、FOCAL-Random、FOCAL-Geometry 和 FOCAL-ConstraintRisk。FOCAL membership violations 为 `0`，network calls 为 `0`；20 个冻结冒烟任务共 140 次主运行，Random 使用 3 个种子；全量回归为 `551 passed, 7 skipped`。

本任务只证明最小无学习 FOCAL 控制组的正确性和可运行性，不证明 Value-only 学习有效，也不实现 CBS 或多机器人互补性。

## V1-2R status: PASS_WITH_LIMITATION

V1-2R 已修复 continuation 终止证明与 A/B/C/D/E 标签合同：A=`OPTIMAL_PROVEN`，E=`INFEASIBLE_PROVEN`，预算/墙钟截断只能进入 B/C/D；旧 V1-2 输出保留为历史基线，未在原目录原地修复。由于冻结 config hash 与正式 JSONL 行级 config hash 不一致、proof boolean 未逐行保存、缓存独立重跑与完整并行重建/hash 对照未完成，不能记录为无条件 `PASS`。

Pilot 仅使用 20 个 train-only 任务，预算为 `3000/10000/30000/50000`，冻结最小通过预算 `30000`：A+B=`93.333%`、A=`75%`、D=`3.333%`。Frozen Test manifest 在 Pilot 前锁定且未参与任何选择。

正式数据任务数 Train/Validation/Test=`180/60/120`，样本数=`1611/537/1074`，标签 A/B/C/D/E=`2484/342/0/180/216`；正式 JSONL 行内预算、行级 config hash、label contract 和 oracle commit 各自唯一，跨 split 泄漏、重复和 spot-check 错误均为 `0`。但冻结文件记录的 config hash 为 `f1c8ca…`，正式行级 hash 为 `2a7317…`；proof boolean 未逐行保存，缓存独立重跑、完整并行重建/hash 比较和完整 pytest skipped/warning/启动 commit 原始记录缺失。证据目录：`artifacts/v1_2r_continuation_dataset/`。

本任务不执行 Value-only 训练、不实现 V1-3、不使用 Frozen Test 选择预算；V1-3 继续保持锁定。
