# PROJECT_STATUS

## 当前权威状态（2026-07-23）

当前 Gate：`PRE_IDEA_VALIDATION`
当前执行任务：`NONE`
数据可用性：`DATA_READY_WITH_LIMITATIONS`
核心 Idea：`NOT_EVALUATED`

| 阶段 | 状态 | 当前解释 |
|---|---|---|
| R0 | `PASS` | 搜索基础、Anchor、状态和资源合同已冻结并有证据 |
| V1-1 | `PASS` | 非学习 FOCAL 控制组已完成 |
| V1-2R | `PASS_WITH_LIMITATION` | 可作为快速 Idea MVP 候选数据，但不是论文级完整冻结数据 |
| V1-3 | `LOCKED` | 未获总控任务卡，不得开始 Value-only 训练 |
| V1-4 | `BLOCKED_BY_OFFLINE_GATE` | 等待最小离线 Idea Gate |
| V2 | `BLOCKED_BY_V1_GATE` | 不得提前进入多机器人互补性验证 |
| P1-P5 | `BLOCKED_BY_IDEA_MVP` | 不得进入论文规模工程 |
| Q1 | `BLOCKED` | 不得进行一区升级验证 |

当前唯一允许记录的候选路线为：G0 最小数据前置核验 → G1 最小离线学习 Gate → 若离线有信号，再由新任务卡授权 G2 最小在线 FOCAL Gate。该路线只是候选，不是已授权执行任务。

## 数据与研究状态

`V1-2R = PASS_WITH_LIMITATION`。正式 JSONL 行内为单一预算 `30000`、单一行级 config hash `2a7317b0929a59078f497aa41e6337b3eaf27720c14de87d8a875bb9036f4f09`、单一 label contract 和单一 oracle commit；任务数 Train/Validation/Test=`180/60/120`，样本数=`1611/537/1074`，标签 A/B/C/D/E=`2484/342/0/180/216`，泄漏、重复和 spot-check 错误为 `0`。

限制包括：冻结文件使用的 generator config hash 为 `f1c8ca2951310a06dbe7e45442122ead8a7d9e79dd4327c70c62ee95157bc793`，与正式行级 hash 不一致；正式数据行未逐行保存 `optimality_proven`、`infeasibility_proven`；未明确保存缓存独立重跑次数；未完成全量正式数据的独立串行/并行重建与最终 hash 比较；pytest 摘要缺少完整 skipped 名称、warning 和启动 commit 原始现场。因此数据状态必须保持 `DATA_READY_WITH_LIMITATIONS`。

Value-only 离线学习、在线 Value-only FOCAL、相对 Geometry/ConstraintRisk 的收益、两区潜力均为 `NOT_EVALUATED`。未获 `TASKS.md` 顶部明确任务卡前，任何 Agent 不得自行训练、运行 V1-3、接入在线 FOCAL、启动 CBS 或扩大项目。

## V1-1 status: PASS

V1-1 已实现并验证最小无学习 FOCAL 控制组：Anchor-compatible、FIFO、Random、Geometry、ConstraintRisk。FOCAL membership violations 为 `0`，network calls 为 `0`；冻结 20 个单机器人任务完成 140 次主运行，Random 使用 seeds `11/17/23`，同 seed pop 序列复现通过。全量回归为 `551 passed, 7 skipped`，`compileall` 通过。

证据目录：`artifacts/v1_1_focal_controls/`。V1-1 实现提交：`1d647f3`。本任务只验证控制组正确性、公平接口和可运行性，不验证学习 Idea 的有效性，不训练模型，不实现 Value-only、CBS 或多机器人互补性。总体完成度不作为当前权威状态字段，核心学习 Idea 仍未验证。

## V1-2R status: PASS_WITH_LIMITATION

V1-2R 修复了 continuation 终止证明：A 仅由真实 `OPTIMAL_PROVEN` 产生，E 仅由有限 OPEN 耗尽的 `INFEASIBLE_PROVEN` 产生，预算/墙钟截断不得标为 E；B/C/D 按 incumbent、OPEN lower bound 和 censored contract 分类。

Pilot 仅使用 20 个 train-only 任务，预算严格为 `3000/10000/30000/50000`，冻结最小通过预算 `30000`：A+B=`93.333%`、A=`75%`、D=`3.333%`。Frozen Test manifest 在 Pilot 前锁定，未用于预算、采样或标签规则选择。

正式数据来自单一预算、单一配置、单一 repair commit 与 `continuation-label-v2` 合同：任务数 Train/Validation/Test=`180/60/120`，样本数=`1611/537/1074`，标签 A/B/D/E=`2484/342/180/216`；跨 split effective-state 泄漏、重复和 spot-check 错误均为 `0`。证据目录：`artifacts/v1_2r_continuation_dataset/`；旧 `artifacts/v1_2_continuation_dataset/` 保持不变。

本任务不执行 Value-only 训练、不实现 V1-3、不使用 Frozen Test 选择预算。V1-3 继续保持锁定，下一步仅可在独立复核授权后决定。

## R0-2 status: PASS (authoritative)

R0-2 has passed the finite search-graph, state-key, fixed-edge-cost, H_plan/resource-budget, terminal-wait, duplicate/stale/reopen, C_path, Oracle, regression, and evidence gates. V1 is now the pending Idea-first stage under PLAN-REV-1.

> **权威状态（2026-07-23）：**研究主线和执行状态以本文件顶部、`TASKS.md` 顶部和 `docs/11_CURRENT_PROJECT_STATE_AND_NEXT_GATE.md` 为准。下方旧 Gate 和“下一项任务”段落均为按时间保留的历史证据；`docs/07`–`docs/09` 继续作为方法、阶段和实验矩阵合同。

## 历史状态记录（不覆盖上述 PLAN-REV-1 权威状态）

以下 R0-1/R0-1R 历史段落保留原始证据和当时的执行上下文，不再覆盖本文件顶部的当前阶段、唯一下一项任务和解锁条件。

## 当前 Gate（历史记录）

`R0：搜索合同与可采纳性`

## 历史记录：当前唯一状态（已失效）

`R0-1R：独立复核 Anchor 公式、扩大有限代价 Oracle 覆盖并冻结可采纳性证据。`

- T207 与旧 T300–T504 路线状态为 `SUPERSEDED_BY_FROZEN_CONTRACT_V1`；它们未执行且不代表完成。
- APG/PPO 的既有代码、日志和结果保留为历史基线，不再决定当前任务顺序。
- R0-1R 已完成并通过；不得开始 R0 后续任务，仍不得实现 FOCAL、CBS、节点价值学习或论文级实验。

## R0-1 目标容差下 Anchor 可采纳性（PASS）

- 当前 Anchor 使用共享目标区域残差：
  `d_p=max(0, ||p-p_g||-eps_p)`、`d_v=max(0, ||v-v_g||-eps_v)`。
- 当前离散动力学在步末裁剪速度、但位置更新使用步前速度和恒加速度公式；合法速度状态的
  `v_eff=vmax+0.5*a_bar*dt`，`a_eff=a_bar`，其中 `a_bar=min(primitive_library.amax, dynamics.amax)`，无独立动力学上界时使用固定原语上界。
- 由于真实搜索接口允许超限初始速度，R0-1R 将位置分母扩展为
  `max(vmax, ||v||)+0.5*a_bar*dt`，并在速度超限时覆盖首步裁剪跃迁；合法可达状态上的公式不变。
- 当前任务映射为 `primitive_steps=2`、`dt=0.5`、固定 5 原语、边代价 `1.0 s`、精确离散时间键、位置/速度分辨率 `0.125/0.25`；代码 `max_time_steps` 作为任务 `H_plan`，`max_expansions` 保持资源预算。
- 原 R0-1 Oracle 为 16 个场景、5186 个状态、69 个有限代价状态；R0-1R 扩展 Oracle 为 13 个配置、128014 个检查状态、857 个有限代价状态，其中 780 个有限非目标状态、77 个目标状态、127157 个不可行状态。十个分层均不少于 20 个，最小为 `velocity_only=28`。
- 单步解析/枚举审计得到 `v_eff=1.75` 与最大位置变化率 `1.75`，`a_eff=1.0` 与最大速度变化率 `1.0`；过估计反例 0，最大过估计 `0.0`，最小 slack `0.0`，容差 `1e-9`。
- R0-1/R0-1R 定向测试 `14 passed`；Motion-Primitive A* / T108 回归 `26 passed`；完整测试 `525 passed, 7 skipped`；Python 编译检查通过。
- 证据目录：`artifacts/r0_1_anchor_admissibility/`。本结论不扩展到 13 原语、变时长边、非时间代价、其他动力学或完整 FOCAL/CBS 次优性。
- R0-1 原提交：`cc387f8dd551ae503721b9128e0998e7500243fa`；R0-1R 独立提交信息：`R0-1R strengthen anchor admissibility evidence`；最终提交哈希以 Git HEAD 为准。

## T205 APG 正式训练（BLOCKED_MODEL_QUALITY，未完成）

- 实现共享 20,997 参数 MLP 的 Adam trainer、地图组件缓存、确定性 map-grouped
  batch、T203 curriculum/梯度裁剪、validation-only checkpoint 选择、独立
  test 入口和十次均匀随机离散原语基线。
- 原始 4000-update 预算因 CPU 运行约束，在首次 test 前统一冻结为每 run
  80 updates（H=4/8/16/32 为 10/10/20/40）；A/B 与三个 seed 完全同预算。
- 六个 run 均完成且参数真实更新，无非有限 loss/梯度/参数；480 次更新全部
  触发裁剪。`apg_a` 仅依据 validation 聚合选择并在 test 前冻结。
- 选中配置平均 validation loss 从 `1001.478597` 降至 `5.227402`，下降
  `99.2396%`；三个 seed 的最终 H=32 后窗口训练 loss 均低于前窗口。
- 一次性 test 的三个 APG seed 成功率均为 0；随机控制十次 trial 平均成功率
  同为 0。四个 family 的 APG 成功率均为 0，平均静态违规率为 `66.67%`，
  goal reach rate 为 0，动力学违规率为 0。
- 质量门失败项：APG success 未达到 10%；未比随机高 5 个百分点；没有两个
  family 优于随机。T205 保持未完成，状态为 `BLOCKED_MODEL_QUALITY`。
- 全部 checkpoint、训练曲线、冻结选择、test、随机基线和失败证据位于
  `artifacts/t205/`。Task Set v1、搜索器和第三方源码均未修改。
- 本轮未启动 T206，未实现 PPO、搜索排序或 CBS；下一项唯一任务仍为 T205。
- 专用测试依次为 `13/3/2/2/2/1 passed`；APG 回归
  `128 passed, 3 skipped`，task-set 回归 `17 passed, 1 skipped`，
  core/search 回归 `263 passed, 2 skipped`，全量测试
  `494 passed, 7 skipped`。质量验收脚本按设计以退出码 1 报告三项未满足指标。

## T204 APG Task Set v1（已完成）

- 建立 schema v1 canonical 数据：train 256、validation 64、test 128，共
  448 个任务；每个 split 四类任务等量，高冲突任务占 50%。
- split seed 固定为 `20401/20402/20403`；448 个 task ID 和内容签名全局
  唯一，split 之间无泄漏，五个 canonical 文件可逐字节重复生成。
- 7 张地图包含共享开放地图以及 static/mixed 的三个 split 变体；后两类
  occupancy hash 在 split 间各不相同。
- 所有任务经 T107 无学习 A* 实际审计，成功率 100%；time/mixed 的无约束
  参考轨迹均真实违反新增约束，约束版本均成功。最大 14 controls、7 decision
  steps、203 expansions，未超过最终 curriculum。
- 新增 canonical JSONL/manifest IO、哈希验证、按地图 batching、无状态
  sampler，以及使用 T104/T105 和动力学边界的独立 rollout evaluator。
- 未训练 policy 的四任务接口 demo 成功率为 0，明确仅是冒烟结果；policy
  参数未变化，未创建 optimizer、未 backward、未执行 step。
- 数据位于 `data/apg_tasks/v1/`，代码位于 `src/diffguide_cbs/tasksets/`，
  审计、演示和日志位于 `artifacts/t204/`。
- 未引入依赖，未修改搜索器或第三方源码，未实现 PPO。本轮未启动 T205；
  下一项唯一任务为 T205。
- 专用测试分别为 `9 passed`、`2 passed`、`2 passed`、
  `3 passed, 1 skipped`、`1 passed`；T200–T203 回归
  `176 passed, 4 skipped`，核心组件回归 `237 passed, 2 skipped`，
  T107/T108 回归 `26 passed`，独立验收通过，全量测试
  `471 passed, 7 skipped`。

## T203 短视界 curriculum 与梯度裁剪（已完成）

- 新增不可变课程阶段、配置和进度记录；调度为 `4/8/16/32`，每阶段 2 个
  update，零起始、左闭右开，名义调度结束后稳定停留在最终视界。
- T201 rollout 新增单次 `decision_horizon` 覆写；默认输出兼容原行为，覆写
  不修改配置，4/8/16/32 视界均完成真实前向、损失和反向传播。
- 新增 APG 全局 L2 梯度裁剪。裁剪前检查有限性及稀疏布局，无梯度和零梯度
  保持稳定；裁剪不改变参数、不清空梯度，也不创建或调用 optimizer。
- 确定性演示使用 `B=4`、`P=2`、temperature `0.8`、CPU float32 和
  `max_norm=1.0`，覆盖 9 个 update（含调度结束后一步），至少一次真实裁剪，
  重复执行指标一致且参数不变。
- 实现与证据位于 `src/diffguide_cbs/apg/`、`tests/test_apg_curriculum*.py`、
  `tests/test_apg_gradient_clipping.py`、`scripts/*t203*` 和 `artifacts/t203/`。
- 课程、裁剪、集成测试分别为 `7 passed`、`3 passed`、`1 passed`；T201/T202
  回归 `117 passed, 3 skipped`，T200 回归 `48 passed, 1 skipped`，组件回归
  `189 passed, 2 skipped`，T107/T108 回归 `26 passed`，独立验证通过，全量
  测试 `454 passed, 6 skipped`。
- 未增加依赖，未修改第三方源码；未实现数据集、optimizer、训练、PPO、
  搜索或 CBS。本轮未启动 T204，下一项唯一任务为 T204。

## T202 六类可微 APG 损失（已完成）

- 新增严格的 `APGLossConfig`、`APGLossResult` 和 `APGLoss`，实现目标、
  T103 静态 SDF、闭区间动态圆禁区、控制、平滑及二维动力学边界六类损失。
- 静态和动态项使用稳定 Softplus 平滑铰链；动态 active mask 完全张量化，
  支持 `M=0`、无 active constraint 和 padding，禁区半径不重复叠加机器人半径。
- 总损失严格按六个显式非负权重相加；全零权重仍返回可 backward 的零 Tensor。
  没有自动权重归一化、running statistics 或 adaptive weighting。
- 真实 T201 rollout 的 total、策略参数和初始状态梯度有限；六个组件已独立
  诊断。硬边界 rollout 的 boundary 为零，人工二维 L2 越界数据产生正惩罚。
- demo 中 goal 项占绝对加权和约 `99.84%`，如实记录为 T203/T204 调参风险，
  本轮未自动改变权重或宣称权重已调优。
- T104/T105 仅在 loss 计算后独立报告安全性；随机初始化策略的四条轨迹并非
  全部安全，未将可微损失误报为安全真值或训练成功。
- 演示和证据位于 `artifacts/t202/`。未引入依赖，未实现 optimizer、参数
  更新、curriculum、训练、PPO 或搜索集成，也未修改第三方源码。
- T202 专用测试 `72 passed, 1 skipped`；T201 回归 `40 passed, 2 skipped`；
  T200 回归 `48 passed, 1 skipped`；动力学/几何/原语回归
  `143 passed, 2 skipped`；T107/T108 回归 `26 passed`；独立验收通过，
  全量测试 `438 passed, 6 skipped`。
- 当前 Gate 为 G2：T200–T202 已完成；下一项唯一任务为 T203，本轮未启动。

## T201 闭环可微 APG rollout（已完成）

- 新增两层 128 单元 Tanh MLP，输入 T200 flatten observation，输出全部
  固定原语 raw scores；默认 `F=29`、`N=5` 时参数量为 `20,997`。
- 新增严格的 rollout batch/config/result 契约和纯张量观察构建接口。
  每个决策步重新计算状态、goal delta、九点 SDF 和相对约束时间。
- 使用 temperature Softmax 对完整 `[N,P,2]` 原语张量做可微凸组合，再由
  双积分器闭环传播；没有 argmax、top-k、采样或动作删除。
- 验证 policy 参数、初始状态及 SDF 条件梯度非零且有限，并完成
  decision horizon 4/8/16/32 的前向和反向冒烟。
- 演示和证据位于 `artifacts/t201/`。T201 未实现正式损失、optimizer、
  训练、PPO 或搜索集成，也未修改第三方源码。
- 专用 policy/rollout 测试为 `22 passed, 1 skipped` 和
  `18 passed, 1 skipped`；T200 回归 `48 passed, 1 skipped`，
  dynamics/primitives 回归 `109 passed, 2 skipped`，T107/T108 回归
  `26 passed`；独立验收通过，全量测试为 `366 passed, 5 skipped`。
- 当前 Gate 为 G2：T200–T201 已完成；下一项唯一任务为 T202，本轮未启动。

## T200 策略观察与动作张量契约（已完成）

- 新增不可变批量 `PolicyObservation`、`PolicyObservationSpec`、
  `PrimitiveScoreAction` 和 `PrimitiveActionSpec`，固定字段、shape、
  dtype/device、flatten 顺序和完整稳定排序语义。
- 新增确定性观察构建器：九点圆盘 SDF 净空、相对目标与相对时空约束；
  约束溢出仅截断策略输入，不修改调用方完整约束。
- 固定原语动作是 `[B,N]` 全量评分而非连续加速度；列索引等于
  `primitive_id`，同分按较小 ID，极低分原语仍保留。
- 演示、自动验收和证据位于 `artifacts/t200/`；未引入新依赖，未修改
  第三方源码，未实现 APG、PPO、top-k 或搜索接入。
- 专用测试分别为 `29 passed` 和 `19 passed, 1 skipped`；T106、T107、
  T108 回归分别为 `39 passed, 1 skipped`、`19 passed`、`7 passed`；
  独立验收通过，全量测试为 `326 passed, 3 skipped`。
- 当前 Gate 为 G2：T200 已完成；下一项唯一任务为 T201，本轮未启动。

## T108 四类单机器人场景验收（已完成，Gate G1 通过）

- 新增不可变 `SingleAgentScenario` 数据套件，统一使用 `dt=0.5`、`vmax=1.5`、`amax=1.0`、5 个 levels=1/steps=2 固定原语和标准 A* 权重。
- 无障碍成功：9 expansions、40 generated、cost 3.0；单矩形障碍的直接线段经独立静态检查无效，绕行成功：203、1010、7.0。
- 0.75 m 窄通道在 0.50 m 有效机器人直径下成功：42、205、5.0，采样最小净空 0.125 m；0.50 m 收紧对照三次均在 3000 expansions 有限失败。
- 时间禁区基线成功且会违反新增约束；约束版本以纯时间延迟成功：24 expansions、115 generated、cost 4.0。
- 六个场景（四个正式场景、时间基线、收紧对照）均真实运行三次；除墙钟时间外，轨迹、控制、状态和搜索指标完全确定。
- 为满足失败诊断证据，T107 结果补充 time/static/constraint/closed 四类 pruning 计数；未改变搜索行为或结果。
- 所有成功轨迹均通过独立动力学回放、T104 静态连续检查和 T105 完整时空检查；T103 SDF 净空仅作辅助指标。
- 专用测试 `7 passed`；T107 回归 `19 passed`；组件回归 `237 passed, 2 skipped`；磁盘结果验收通过；全量测试 `278 passed, 2 skipped`。
- 证据位于 `artifacts/t108/`。T108 是 Gate G1 的最后任务，因此 Gate G1 已通过；下一项唯一任务为 T200，本轮未启动。

## T107 无学习 Motion-Primitive A*（已完成）

- 新增确定性 `MotionPrimitiveAStar`、严格配置和结果结构；状态键量化位置与速度并保留精确离散时间。
- 每次正常扩展通过一次 `DifferentiableDoubleIntegrator.rollout` 批量传播完整固定原语集，不进行随机、top-k、动作删除或学习排序。
- 边代价为控制步数乘 `dt`；启发式为位置/速度时间下界；heap 使用 `(f,h,g,node_id)` 稳定排序，closed 使用 best-g、stale 检查和 reopen 语义。
- 静态合法性使用 T104 连续几何；新增无终点等待的增量时空段检查，中间边使用增量语义，最终重建轨迹使用 T105 完整终点等待语义。
- 轨迹沿 parent 段回溯拼接并独立执行静态、时空和动力学回放验证。
- 真实 demo：开放地图成功（9 expansions，cost 3.0）；缺口墙绕行成功（201，7.0）；封闭墙在 1000 expansions 上限明确失败；时空约束延迟路径成功（24，4.0）。
- 动态约束回归 `22 passed`；T107 专用测试 `19 passed`；组件回归 `237 passed, 2 skipped`；自动验收通过；全量测试 `271 passed, 2 skipped`。
- 证据和逐场景输入、轨迹、指标位于 `artifacts/t107/`。未实现 APG、PPO、CBS、多机器人冲突或 T108。
- 当前 Gate 为 G1（T100–T107 已完成）；下一项唯一任务为 T108，本轮未启动。

## T106 固定运动原语库（已完成）

- 新增不可变 `MotionPrimitive`，仅保存连续编号和非空 `Control2D` 元组，不保存状态、终点、代价或搜索信息。
- 新增 `FixedMotionPrimitiveLibrary`，按二维 L2 球筛选确定性加速度格点；零控制首位，其余按 `(ax, ay)` 升序排列。
- levels=1 和 levels=2 分别生成 5 和 13 个原语；每个原语内部控制恒定，所有原语 horizon 相同且动作范数不超过 `amax`。
- `to_action_tensor` 输出 `[num_primitives, primitive_steps, 2]`，支持 float32/float64、CPU 及可用时 CUDA。
- 直接复用 `DifferentiableDoubleIntegrator.rollout` 验证传播；零控制在零速度下保持不动，在非零速度下表示匀速滑行。
- 专用测试 `39 passed, 1 skipped`；T100–T102 回归 `118 passed, 1 skipped`；自动验收通过；全量测试 `250 passed, 2 skipped`。
- 证据位于 `artifacts/t106/`。未实现 KinoA*、节点扩展、碰撞筛选、启发式或学习排序。
- 当前 Gate 为 G1（T100–T106 已完成）；下一项唯一任务为 T107，本轮未启动。

## T105 轨迹与时空约束连续碰撞检测（已完成）

- 新增不可变、带 slots 的 `SpaceTimeConstraint`，严格验证智能体编号、圆形禁区几何和闭时间区间。
- 新增 `SpaceTimeCollisionChecker`：在约束闭区间与轨迹分段的实际重叠子区间上做线性插值和点到线段距离检查；内部、边界和相切均判为碰撞。
- 轨迹结束后采用终点无限等待语义；单状态轨迹同样从其时间起在终点等待。
- 检测器检查调用方传入的全部约束，不按 `agent_id` 过滤；约束半径已表示完整禁区半径。
- 专用动态碰撞测试 `20 passed`；核心类型测试 `48 passed`；T103/T104 回归 `58 passed`；自动验收通过；全量测试 `211 passed, 1 skipped`。
- 证据位于 `artifacts/t105/`。未实现双轨迹冲突、`Conflict`、T106 或 T401。
- 当前 Gate 为 G1（T100–T105 已完成）；下一项唯一任务为 T106，本轮未启动。

## T104 静态连续碰撞检测（已完成）

- 新增 `StaticCollisionChecker`，直接使用占用单元闭合 AABB 和地图矩形，不调用 T103 SDF 查询判定碰撞。
- 状态检查支持圆盘半径与安全裕度；障碍接触和地图边界接触均判为碰撞。
- 线段检查使用端点/共线相交、线段间距离及线段—AABB 距离，并以扩张线段包围盒作安全 broad phase。
- `trajectory_static_valid` 对相邻状态间的分段线性中心路径逐段连续检查，能检出端点安全但中间穿墙。
- 专用测试 `24 passed`；T103 回归 `34 passed`；T100–T103 回归 `135 passed, 1 skipped`；自动验收通过；全量测试 `174 passed, 1 skipped`。
- 本模块不声称验证双积分器时间步内的二次曲线；未实现动态碰撞、时空约束或 T105。
- 当前 Gate 为 G1；下一项唯一任务为 T105。

## T103 占用栅格 SDF 与圆盘净空查询（已完成）

- 新增 `OccupancyGridSDF`：以 `[height,width]` 布尔占用栅格、世界原点和分辨率预计算单元中心有符号距离。
- 自由/占用单元分别使用分块 `torch.cdist` 最近中心距离和半单元修正；全自由地图使用有限填充值并由地图边界限制距离。
- `point_sdf` 使用世界坐标到中心索引的转换、双线性插值及地图矩形有符号边界距离；地图外为负。
- `circle_clearance = point_sdf - radius`；查询支持任意前导维、float32/float64、buffer device 迁移和 positions autograd。
- 专用测试 `34 passed`；T101/T102 回归 `70 passed, 1 skipped`；自动验收通过；全量测试 `150 passed, 1 skipped`。
- 该模块是快速栅格 SDF 近似，不是最终连续碰撞验证器；未实现轨迹碰撞、时空约束或 T104。
- 当前 Gate 为 G1；下一项唯一任务为 T104。

## T102 动力学速度与加速度边界（已完成）

- `DifferentiableDoubleIntegrator` 新增可独立启用的 `vmax`、`amax`，省略时保持 T101 无边界行为。
- `clamp_action` 与 `clamp_velocity` 使用二维 L2 球投影，支持任意前导维、dtype/device 保持及 autograd，不采用逐轴裁剪。
- `step` 先投影动作，再用 T101 解析公式更新位置和候选速度，最后只投影下一速度；`rollout` 逐步复用相同语义。
- T102 专用测试 `33 passed`；T101 回归 `37 passed, 1 skipped`；自动验收通过；全量测试 `116 passed, 1 skipped`。
- 未使用 NumPy、detach 或 no_grad；未实现位置边界、SDF、碰撞检测或 T103。
- 当前 Gate 为 G1；下一项唯一任务为 T103。

## T101 可微二维双积分器（已完成）

- 新增 `DifferentiableDoubleIntegrator`，以解析恒加速度离散公式实现批次张量 `step` 和多步 `rollout`。
- `step` 接口为 `[batch, 4] + [batch, 2] -> [batch, 4]`；`rollout` 为 `[batch, 4] + [batch, horizon, 2] -> [batch, horizon + 1, 4]`，包含初始状态并支持零 horizon。
- 输入验证覆盖 Tensor 类型、浮点 dtype、shape、batch、dtype 和 device 一致性；输出保持 dtype、device 与 autograd 计算图。
- 专用测试 `37 passed, 1 skipped`；跳过项仅为当前 CPU 环境无法执行的 CUDA/CPU device mismatch 测试。自动验收通过，全量测试 `83 passed, 1 skipped`。
- 大 action 按解析公式直接传播；未实现速度或加速度裁剪、碰撞、原语、搜索或 T102。
- 当前 Gate 为 G1；下一项唯一任务为 T102。

## T100 核心规划数据结构（已完成）

- 新增不可变、带 slots 的 `State2D` 和 `Control2D`，验证数值有限性，并拒绝非法离散时间步。
- 新增 `Trajectory`，验证非空状态序列、状态/控制长度关系、元素类型、非负有限 cost 和严格递增时间。
- `Trajectory` 防御性复制输入列表，并提供 `start`、`end`、`duration_steps` 与控制段数量接口。
- 专用测试 `31 passed`，自动验收输出 `T100 core types validation passed`，全量测试 `46 passed`。
- 未引入第三方依赖；未实现动力学、边界裁剪、碰撞检测或 T101。
- 当前 Gate 为 G1；下一项唯一任务为 T101。

## T005 正式 db-CBS 二维 benchmark 复现（已完成）

- 锁定 commit `220fc05c8f9dfe41ce02fa0d6bffea9eb71886a6` 的 db-CBS 使用正式启用的 `swap1_double_integrator.yaml` 与 `swap2_double_integrator.yaml` 实例运行成功。
- 配置严格由 `third_party/db-CBS/example/algorithms.yaml` 的 `db-cbs.default` 提取；配置文件 SHA256 为 `46d89961022178535c031d65597fcbca3d6f1860ee32758544d0acaf698f8f72`。
- 单机器人诊断退出码为 0，原始、联合及优化结果均非空，最终轨迹检查通过。
- 正式双机器人实例首次运行即成功，无需重复；退出码为 0，solution cost 为 `12.2`，优化动作数为 `[69, 73]`，最终碰撞量为 `0`。
- 官方 benchmark 同款 `check_trajectory_multirobot` 检查器退出码为 0；最大状态跳跃、状态边界、控制边界和最大碰撞均为 0。
- T005 已完成，Gate G0 已通过；下一项唯一任务为 T100，但本轮未启动 T100。
- 证据目录：`artifacts/t005/runtime_diagnosis/`；结构化状态：`artifacts/reproduction/kinodynamic/reproduction_status.json`。

## T005 MessagePack 与 db-CBS 运行推进（历史阶段）

以下内容记录当时的阶段性阻塞，已被上方正式 benchmark 成功结果取代。

- 官方 MessagePack C++ `cpp-3.3.0`（commit `6e7deb809120881634b3ca895e66b2a946084f34`，BSL-1.0）通过外置源码头文件注入；最小 round-trip probe 编译、运行退出码均为 0。
- db-CBS 在全新外置构建目录中配置、构建退出码均为 0。除 MessagePack 外，构建明确需要的 libxcrypt 4.4.36 与 Ipopt 3.14.19 均放在独立前缀，原 Crocoddyl 与 OMPL 前缀未修改。
- 从 db-CBS 官方 README 指向的 TUB Cloud 下载运动原语归档，SHA256 为 `59ca076ae5a92d02542c145dc7fd58a09fbf49801b92ae3d71bb3274948b4e21`；归档未包含独立许可证文件。
- 使用未修改的官方 `example/swap2_demo.yaml` 和 `example/algorithms.yaml` 中 `db-cbs.default` 配置真实运行两次。两次均加载 `double_integrator_0_sorted.msgpack`、进入低层和高层搜索，随后在同一处触发上游异常 `Internal error: constraint violation in solution!`，退出码 134，未生成成功解。
- T005 保持未完成，G0 保持未通过；下一项唯一任务仍为继续 T005。本轮未启动 T100。
- 证据：`artifacts/t005/msgpack_attempt/`、`artifacts/t005/runtime_assets/` 与 `artifacts/reproduction/kinodynamic/reproduction_status.json`。

## 历史当前 Gate（已失效）

`G1：无学习的单机器人动力学搜索（T100–T108 已完成，已通过）`

## T005 本轮 Crocoddyl 依赖调查（仍阻塞）

- 原有 `/home/xianyang/.t005-mamba-home/env` 未修改；新建的 `/home/xianyang/.t005-mamba-home/env-crocoddyl` 在一次 conda-forge transaction 中安装了 Crocoddyl 1.8.1、Pinocchio 2.6.9 和相关依赖。
- 外置 `find_package(crocoddyl REQUIRED)` probe 成功，db-CBS 在外置目录配置成功。为兼容上游旧式 `EIGEN3_INCLUDE_DIR` 变量，配置命令只显式传入已发现的 conda Eigen 头目录；未改第三方 CMake 或源码。
- db-CBS 构建首次实际错误为 dynoplan 所需的 `ompl/base/objectives/ControlDurationObjective.h` 不存在。当前 conda-forge 与 Crocoddyl 1.8.1 同解的 OMPL 是 1.5.2，而 dynoplan README 请求 OMPL 1.6。
- 经 `repoquery` 核验，OMPL 1.6 可用，但与 Crocoddyl 3.2.1 所需的 libboost ABI 范围不相容；第二个完整 solver transaction 未创建。未真实运行 planner，T005 和 G0 保持未完成。
- 证据、命令和原始配置/构建日志：`artifacts/t005/crocoddyl_attempt/`；状态记录：`artifacts/reproduction/kinodynamic/reproduction_status.json`。
- 本轮未启动 T100 或其他后续任务。

## T005 OMPL 1.6 源码兼容尝试（仍阻塞）

- 官方 OMPL `1.6.0` tag（commit `e2994e580fcba0eb117e38bd1dc7439c4beb35ef`，BSD-3-Clause）已在 `artifacts/t005/ompl_source_attempt/source/` 外置获取且被 Git 忽略；未写入 `third_party/` 或 `src/`。
- 使用 `/home/xianyang/.t005-mamba-home/env-crocoddyl` 的 conda-forge GCC、CMake、Boost、Eigen 等工具链，OMPL 1.6 已在独立前缀 `/home/xianyang/.t005-mamba-home/ompl-1.6-prefix` 配置、编译、安装成功；其 CMake probe 确认版本 1.6.0 和该独立前缀。
- 以新 OMPL 重新配置 db-CBS 成功，原 `ControlDurationObjective.h` 缺失问题未再出现。db-CBS 新的首个错误是 `third_party/db-CBS/src/db_astar.hpp:7` 缺少 `msgpack.hpp`；未修改上游源码，也未进入 db-LaCAM。
- T005 与 G0 仍未完成；没有 planner 实际运行结果。完整证据位于 `artifacts/t005/ompl_source_attempt/`。

## 最近一次成功命令

```powershell
.venv/Scripts/python.exe scripts/verify_third_party.py --output third_party/THIRD_PARTY_MANIFEST.json
```

结果：六个仓库全部通过目录、Git、SHA、README、许可证来源和 submodule 校验。

## 已完成

- [x] 第三方仓库下载并固定 commit
- [x] Python 环境建立
- [x] 基础单元测试框架建立
- [x] APG 官方最小示例复现
- [x] EECBS 官方小实例复现
- [ ] db-CBS 或 db-LaCAM 官方示例复现

## 当前阻塞

- Windows MSYS2 的历史失败仍保留：db-CBS 与 db-LaCAM 在缺少 Eigen3 时退出。
- 本轮 WSL Ubuntu 24.04 用户级 conda-forge 前缀已实际建立，使用 GCC 14.3.0、CMake 4.4.0，并定位到 Eigen、Boost、yaml-cpp、FCL、OMPL、OctoMap、libccd、LZ4 的同一 Linux ABI 包。
- db-CBS 与 db-LaCAM 的官方外置 CMake 均已越过 Eigen3，随后在 `dynoplan/CMakeLists.txt` 无条件 `find_package(crocoddyl REQUIRED)` 时退出。Crocoddyl 与本次 FCL/OMPL 所需 Boost 版本在该 channel 中无可解组合；未混用 ABI、安装系统包或修改第三方 CMake。

## T005 阶段性证据

- 状态、原始 CMake stdout/stderr 与说明：`artifacts/reproduction/kinodynamic/`。
- db-CBS 尝试：锁定 commit `220fc05c8f9dfe41ce02fa0d6bffea9eb71886a6`，官方 `example/swap2_demo.yaml` 两机器人示例；外置配置退出码为 1。
- db-LaCAM 回退尝试：锁定 commit `91dbf49239179280fc85789509811eac04a3d1a7`，README 指明的 `example/alcove-unicycle.yaml` 2D 示例；外置配置退出码为 1。
- 自动校验：`scripts/verify_t005_kinodynamic_reproduction.py` 与 `tests/test_t005_kinodynamic_reproduction.py`；其验证已保存的阻塞证据、锁定 SHA、MIT 许可证、日志路径和第三方工作区清洁性，不把阻塞状态误报为成功。
- 命令、环境、依赖清单和测试输出：`artifacts/t005/`。
- T005 仍未完成，G0 仍未通过；本轮未启动 T100 或后续任务。
- 新增 Linux 尝试日志：`artifacts/t005/linux_attempt/` 与 `artifacts/reproduction/kinodynamic/attempts/linux_db_cbs/`、`attempts/linux_db_lacam/`。

## T004 证据

- 复现模式：`minimal_forward_backward`；官方完整训练入口先行尝试，但缺少安全缩短训练和重定向输出的 CLI 参数，且公共导入链缺少 `scikit-learn`，因此转入保底路径。
- 官方调用：`CartpoleDynamics` 与 `Net` 均从 `third_party/apg_trajectory_tracking/` 导入；4 步 rollout 后完成状态损失、backward 和 SGD 更新。
- 环境：Python 3.10.20、PyTorch 2.9.1、CasADi 3.7.2、CPU。隔离环境为 `.venv-apg-runtime/`；PyTorch 仅通过临时只读路径复用既有 `drones` 环境。
- 结果：loss `0.3717883229255676`，gradient norm `4.108252442261498`，10 个参数梯度非零，梯度有限，optimizer step 改变参数。
- 状态、命令和原始日志：`artifacts/reproduction/apg/`。
- 自动校验：`scripts/verify_t004_apg_reproduction.py`、`tests/test_t004_apg_reproduction.py`。
- 许可证边界：APG 仍为 `NO_LICENSE_FILE_FOUND`；只导入和运行官方代码，未复制源码或修改第三方仓库。

## T003 证据

- 复现状态：`artifacts/reproduction/eecbs/reproduction_status.json`。
- 输入：`third_party/EECBS/random-32-32-20.map` 与 `random-32-32-20-random-1.scen` 的前 4 个官方场景行。
- 命令：外置 EECBS 二进制以 `-k 4 -t 60 --suboptimality=1.2` 运行；完整命令见 `artifacts/reproduction/eecbs/command.txt`。
- 结果：退出码 0，求解成功；runtime 0.004 秒，solution cost 101，高层 expanded/generated 为 1/1，低层 expanded/generated 为 472/1011。官方 CSV 未提供 makespan，记录为 `null`。
- 日志和结果：`artifacts/reproduction/eecbs/`，包含原始 stdout、stderr、CSV、路径文件、输入 SHA256、环境和说明。
- 自动校验：`scripts/verify_t003_eecbs_reproduction.py`、`tests/test_t003_eecbs_reproduction.py`。
- 限制：这是离散 MAPF 外部参考，不是连续动力学规划复现，也不支持关于 DiffGuide-CBS 或 APG 的性能结论。

## T002 证据

- 结构化运行状态：`third_party/THIRD_PARTY_RUNTIME_STATUS.json`，与 T001 manifest 的目录、commit、地址和许可证交叉校验。
- 自动校验：`scripts/verify_t002_runtime_status.py`、`tests/test_t002_runtime_status.py`。
- 日志与命令：`artifacts/t002/`。
- 设计决定：仅在 `artifacts/t002/` 外置构建目录执行无场景探测；不修改第三方源码，不安装额外依赖，不运行 EECBS 实例、APG 训练或 kinodynamic 示例。
- 运行结果：EECBS 已成功编译并打印 CLI 帮助；APG、db-CBS、db-LaCAM、K-CBS 的阻断原因均写入状态文件和原始日志；mapf-visualizer 为可选可视化器，未在源树内构建。

## T001 证据

- 安全修正版：`scripts/bootstrap_third_party.sh`。
- 自动校验：`scripts/verify_third_party.py`、`tests/test_third_party_bootstrap.py`。
- 版本锁定：`third_party/THIRD_PARTY_COMMITS.txt`。
- 状态清单：`third_party/THIRD_PARTY_MANIFEST.json`，六个仓库均为 `success`。
- 日志：`artifacts/t001/`。
- 主仓库 SHA：EECBS `06ec70585dc4ad73177580a4ef91138335fd4d24`；db-CBS `220fc05c8f9dfe41ce02fa0d6bffea9eb71886a6`；db-LaCAM `91dbf49239179280fc85789509811eac04a3d1a7`；APG `76fd27ac08450c4ea3c01cb633a58a892129469c`；K-CBS `a30772771cbf491676ca05ec04cd6646b4bad9c5`；mapf-visualizer `22f25eb559c3ae392eb97c18e6fc3129cf30d056`。
- 许可证：EECBS 为 USC Research License；db-CBS 与 db-LaCAM 为 MIT；K-CBS 为 BSD-3-Clause；mapf-visualizer 为 MIT；APG 未发现许可证文件，记录为 `NO_LICENSE_FILE_FOUND`。
- 测试：`5 passed`；独立第三方校验退出码为 0。
- 网络处理：仅对下载命令使用 `127.0.0.1:7890`，未修改用户全局 Git 代理。

## T000 证据

- Git：仓库已在 `main` 分支初始化。
- 环境：项目内 `.venv`，Python 3.13.9；完整版本见 `artifacts/t000/environment.txt` 和 `pip_freeze.txt`。
- 测试：`tests/test_project_setup.py` 验证包导入和基础目录。
- 日志：`artifacts/t000/dependency_install.log`、`pip_check.log`、`editable_install.log`、`import_check.log`、`pytest.log`。
- 可复制命令：`artifacts/t000/command.txt`。
- 保守处理：外层目录仅有 ZIP，因此仓库建立在解包后的 `diffdyn_cbs_mvp_starter/`；Windows 默认 `python` 为无效占位程序，改用 `D:/ANACONDA/python.exe` 创建 `.venv`。WSL2 缺少 pip，T000 未修改系统级 WSL 环境。
- 后续风险：当前 PyTorch 为 CPU 版；不阻塞初始化，但训练前需确认是否需要 CUDA 环境。

## 历史下一项任务（已失效）

T105：实现机器人轨迹与时空约束的连续碰撞检测。本轮未启动 T105。
## T205-R1 APG 模型质量修复（已完成）

- 保留 `artifacts/t205/` 初始阻塞证据；原 test 已消费且未参与本轮诊断、候选选择或调参。
- 修复训练前冻结 APG Final Holdout v1：seed `20599`，128 个任务，四类各 32，
  dataset SHA-256 `6ebbf73780ccb6734a020cb1d69102176f26a0c011c8dfdbcd77416d17bbdf9a`；
  与 Task Set v1 三个 split 无内容签名重叠，Oracle 成功率 100%。
- validation-only 诊断未发现 evaluator、终端目标、时间、温度、shape、单位或 tolerance
  实现错误。初始模型 ever-goal 与 terminal-goal 均为 0；64 个 validation 任务中
  32 个在早期首次静态碰撞。原 480/480 次更新均裁剪，代表性 goal 梯度范数
  `168.2371`，明显高于其他项，是全局裁剪持续触发的主因。
- 预注册 R1/R2/R3、种子 `20601/20602/20603`，每 run 固定 1000 updates，
  curriculum 为 `H=4/8/16/32`、`50/50/150/750` updates；9 个 run 全部完成。
- validation 平均成功率：R1 `33.33%`、R2 `50.00%`、R3 `58.33%`。固定安全
  tie-break 选中 R3；其静态违规率 `41.67%`、时空违规率 `0%`，open/static/time
  三类 success 大于 0，Validation Gate 通过。
- 冻结选择后对 Final Holdout 唯一评估一次。R3 三 seed success 为
  `50%/50%/75%`，均值 `58.33%`、标准差 `11.79%`；随机控制 10 trials
  均值/标准差 `0%/0%`，APG 领先 `58.33` 个百分点。open、static、time 三类
  优于随机，最终质量 Gate 通过。
- float32 在 `max_norm=5` 裁剪后可能高几个 ULP；训练器只将内部数值断言改为
  `1e-6` 相对余量，不改变实际裁剪阈值、训练损失或成功判据。
- 证据位于 `artifacts/t205_repair/`；专用测试 `5 passed`，全量测试
  `499 passed, 7 skipped`，独立验收脚本通过。Task Set v1、原 T205 证据、
  搜索器及第三方源码均未修改。
- 当前 Gate 为 G2；T205 已完成。下一项唯一任务为 T206，但本轮未启动；
  未实现 PPO、搜索接入、CBS 或后续任务。
## T206 普通 PPO baseline（已完成）

- 实现离散 `Categorical(logits)` PPO actor、独立 critic、T200 observation 环境、
  固定原语 transition、on-policy buffer、GAE、clipped objective、训练器和确定性评估。
  Actor/critic 参数量分别为 `20,997/20,481`；validation/test 使用稳定 argmax。
- Reward 使用固定 progress、goal、静态碰撞、时空碰撞、控制、时间和动力学项；
  transition 复用 T101/T102、T104、T105 和 T106。正式训练前发现并修复局部 transition
  错误应用终点永久等待的问题；无效运行完整隔离，未混入正式结果。
- 预注册 P1/P2/P3 和种子 `20601/20602/20603`。每 run 完成 1000 updates、
  256,000 environment transitions 和 16,000 optimizer steps；只使用 train，
  每 50 updates 在完整 validation 上确定性评估。
- validation-only 选择 P1：mean success `50%`、any-safety violation `0%`、
  dynamics violation `0%`；open/time 为 `100%`，static/mixed 为 `0%`。
  Validation Gate 通过，选择和三个 checkpoint 已冻结。
- APG Final Holdout v1 未重新生成，SHA-256 保持
  `6ebbf73780ccb6734a020cb1d69102176f26a0c011c8dfdbcd77416d17bbdf9a`。
  冻结后只评估一次并创建访问锁。PPO 三 seed 均为 `50%`，mean/std 为 `50%/0%`；
  uniform random 10 trials mean/std 为 `0.625%/0.7655%`，差值 `49.375` 个百分点。
- PPO family success：open `100%`、time `100%`、static `0%`、mixed `0%`；
  static、spacetime、dynamics violation 均为 `0%`。Final PPO quality Gate 通过。
- APG/PPO 仅作独立策略质量并列报告：APG `58.33%`、PPO `50%`。这不是搜索性能结论；
  本轮未接入 MotionPrimitiveAStar，未实现 T300/T301。
- 专用测试 `12 passed`，集成测试包含其中，独立验收输出
  `T206 PPO training and quality validation passed`，全量测试
  `511 passed, 7 skipped`。T206 已完成；该段记录当时下一项为 T207，现已由顶部冻结合同 v1 状态取代。
## R0-2 status: PASS

R0-2 froze and tested the finite search-graph contract while preserving the existing R0-1/R0-1R evidence and user untracked files. Full regression: 532 passed, 7 skipped.
