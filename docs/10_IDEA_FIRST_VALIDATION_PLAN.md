# Idea-first 验证计划

版本：`1.0`

日期：`2026-07-22`

## 1. 策略调整原因

R0-1、R0-1R、R0-2 已经完成搜索基础、Anchor 启发式可采纳性、有限 Oracle、状态管理、时间预算和累计冲突合同的冻结与验证。它们证明了底层搜索合同可信，但尚未证明“节点价值引导能够降低搜索工作量，并且与累计冲突信息形成互补”这一核心研究 Idea。

因此，项目执行顺序调整为“先验证核心 Idea，再启动论文规模工程”。冻结研究合同仍然有效，但不再把论文规模实现当作 R0 之后的自动下一步。任何未通过 MVP Gate 的结果都不能直接升级为论文规模结论。

## 2. 当前项目位置

R0、V1-1 已完成；V1-2R 只能记录为 `PASS_WITH_LIMITATION`，数据只能记录为 `DATA_READY_WITH_LIMITATIONS`。核心 Idea、离线 Value-only、在线 Value-only FOCAL、相对 Geometry/ConstraintRisk 的收益和两区潜力均为 `NOT_EVALUATED`。旧 APG/PPO 结果只作为 `HISTORICAL / SUPERSEDED` 工程证据，不是当前主线证据。

当前没有已授权执行任务。候选路线为 G0 最小数据前置核验 → G1 最小离线学习 Gate → 若离线有信号，再由高级总控授权 G2 最小在线 FOCAL Gate；候选路线不等于任务卡。

## 3. 总体阶段顺序

| 阶段 | 目标 | 状态 | 解锁条件 |
|---|---|---|---|
| R0 | 搜索基础、可采纳性和累计冲突合同 | `PASS` | 已完成 |
| V1-1 | 最小无学习 FOCAL 控制集 | `PASS` | 已完成 |
| V1-2R | 最小 continuation 数据 | `PASS_WITH_LIMITATION` | 可作快速 MVP 候选数据 |
| V1-3 | 最小 Value-only 训练 | `LOCKED` | 等待授权任务卡 |
| V1-4 | 实验与 Go/No-Go | `BLOCKED_BY_OFFLINE_GATE` | 等待最小离线 Gate |
| V2 | 多机器人价值/冲突互补性 MVP | `BLOCKED_BY_V1_GATE` | 仅 `V1-GATE=PASS` |
| V2-GATE | 多机器人互补性 Go/No-Go | V2 完成后判定 | V2 验收通过 |
| P1-P5 | 论文规模工程、实验和证据 | `BLOCKED_BY_IDEA_MVP` | V1、V2 均通过，或获明确降级批准 |
| Q1 | 一流期刊升级 | `BLOCKED_BY_PAPER_SCALE` | 论文规模内部 Go 标准通过 |
| F | 论文与复现材料冻结 | 后续 | Q1 或论文主线达到冻结标准 |

不存在从 R0 直接进入 6/8/16 机器人、双动力学、5 个训练种子、外部完整基线或论文规模训练的执行路径。

## 4. V1：低层 Idea MVP

### 4.1 V1-1 最小无学习 FOCAL 控制集

V1-1 只实现和验证最小控制集：当前 2D 双积分器、当前 5 个运动原语、单机器人、静态障碍物、现有时空硬约束、Anchor A*、FOCAL-FIFO、FOCAL-Random、FOCAL-Geometry 和 FOCAL-ConstraintRisk。必须正确维护 FOCAL 成员资格；不加入学习、不加入 CBS。

V1-1 的验收标准：每次弹出都属于合法 FOCAL；`w=1` 与 Anchor 行为一致；各方法只改变 FOCAL 内部选择，不改变节点合法性、边代价、终止规则或资源合同；成功率和解代价无异常差异；固定种子可复现；全量回归通过。

### 4.2 V1-2 最小 continuation 数据

数据只用于早期可行性验证，建议规模为 train `100-500`、validation `50-200`、冻结 MVP test `100-500` 个任务。数据固定为当前双积分器和 5 个原语，覆盖 Open、Narrow Passage、Random Clutter 三类地图，以及简单/中等/困难搜索层级。

必须冻结任务清单、种子、划分和生成配置；在可行时记录精确 `J*`，超时任务记录有效代价区间。样本数、节点数、扩展数、单次运行预算和磁盘占用均设上限。不得扩展为论文规模数据集，不得引入第二套动力学数据集。

### 4.3 V1-3 最小 Value-only 训练

只允许线性模型或浅层 MLP。Value-only 为主实验，Value+Rank 仅作辅助对照；不使用 GNN、Transformer、diffusion、GradientTeacher 或大型网络。使用 3 个训练种子、固定训练步数、validation-only 模型选择和一次冻结 MVP test 评估；不得用测试集调参。

### 4.4 V1-4 实验与 Go/No-Go

比较 Anchor A*、FOCAL-FIFO、FOCAL-Random、FOCAL-Geometry、FOCAL-ConstraintRisk、Value-only，以及可选的 Value+Rank。记录成功率、解代价、扩展数、碰撞检查数、PAR-2、推理时间、总时间和 fallback 次数。

V1-Go 必须同时满足：

1. 相对最强非学习基线，成功率差异不低于 `-2` 个百分点；
2. 没有未登记的解代价退化；
3. 困难任务中位扩展数至少降低 `10%`；
4. 3 个种子总体方向一致；
5. 至少一个困难地图族出现清晰正收益；
6. 推理成本没有达到节省量的一个数量级以上；
7. 所有失败任务和负结果完整保留。

V1-No-Go 包括：Value-only 无法超过 Geometry/ConstraintRisk、只在训练集有效、成功率下降、推理成本吞噬收益或种子方向不一致。

V1 失败时暂停 CBS、第二套动力学和 GradientTeacher，先审计标签、输入、采样和损失；不得盲目用更大网络掩盖失败。

## 5. V2：最小多机器人互补性 MVP

V2 只有在 `V1-GATE=PASS` 后启动。规模限定为双积分器、5 个原语、2-4 个机器人，地图限定为 Open、Intersection、Narrow Passage；只使用 minimal CBS-lite、Value-only、FOCAL-ConflictOnly 和 Value-band+Conflict，采用固定的小型任务集。不进入 8/16 机器人、unicycle、5 个训练种子或外部完整基线。

V2 必须验证：CBS 分支语义正确；独立连续碰撞验证为零；`C_path` 不改变动作合法性；Value-only 与 Conflict-only 的结果彼此独立；组合方法是否产生额外收益。

V2-Go 必须满足：所有成功结果均通过独立碰撞验证；组合方法成功率不差于两个组件；组合方法无解代价退化；在高冲突任务上组合方法胜过至少一个单方法。若不能稳定证明组合方法同时优于 Value-only 和 Conflict-only，不得宣称“互补性”成立。

V2 失败时按证据回退：Value 有效而组合无效，则论文主线降为价值引导；Conflict-only 有效而 Value 无效，则停止学习主线；两者都无效，则停止当前题目并重新设计核心假设。任何分支都不得隐藏负结果。

## 6. MVP 预算与冻结规则

V1/V2 的数据量、训练步数、任务数、扩展数、运行时间、磁盘占用和随机种子均须在实验开始前登记。MVP test 集一旦冻结不得调参；所有超时、失败、fallback、无解和负收益任务必须进入原始日志。MVP 的阈值只用于继续/停止决策，不代表论文规模结论，也不等于 Tier 2 证据。

## 7. 论文规模工程解锁条件

仅当 V1 和 V2 均通过，或 V1 通过且高级 AI 明确批准将论文主线降级为 Value-only 时，才可解锁 P1-P5。解锁后保留原论文标准：8/16 机器人、unicycle、5 个种子、完整 train/validation/final holdout、较大 continuation 数据、完整内部基线、至少一个外部动力学多机器人基线、OOD、PAR-2、生存曲线、置信区间、成对统计、资源与失败分析，以及 Q2 证据门。

MVP 通过不会降低或替代最终论文标准，只决定是否值得投入论文规模工程。

## 8. Q1 一流升级解锁条件

Q1 只能在论文规模内部 Go 标准通过后启动，并且还需满足严格搜索理论、GradientTeacher、跨动力学迁移、5 到 3 原语缩减、32 机器人压力测试、至少 2 个 OOD 集合、最新外部基线和高可信真实/实体验证等条件。

## 9. 旧阶段与新阶段映射

| 旧阶段 | 新归属 |
|---|---|
| R1 无学习 FOCAL | V1-1 最小验证；完整版本进入 P 阶段 |
| R2 continuation | V1-2 最小数据；完整数据进入 P 阶段 |
| R3 节点价值 | V1-3/V1-4 MVP；完整训练进入 P 阶段 |
| R4 CBS | V2 最小验证；完整多机器人进入 P 阶段 |
| R5 两区域证据 | P 阶段 |
| R6 理论 | Q1 |
| R7 GradientTeacher | Q1 |
| R8 一流证据 | Q1 |
| R9 论文冻结 | F |

旧阶段的规模、基线和证据要求全部保留，只是后移到相应解锁阶段；旧历史记录不表示当前已完成。

## 10. 当前执行状态

```text
CURRENT_EXECUTION_TASK = NONE
NEXT_TASK = WAITING_FOR_CONTROLLER_TASK_CARD
```

在新的任务卡发布前，不执行 V1-3、V1-4、V2 或任何论文规模工程。未来任何任务仍需遵守 R0 已冻结的搜索图、状态、代价、时间预算、硬约束、重复状态、重开和证据记录合同。
