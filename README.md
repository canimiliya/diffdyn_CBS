# DiffGuide-CBS：节点级残差学习引导的动力学冲突搜索

> **当前权威状态（2026-07-23）：**节点级残差 Value-only + 合法 FOCAL 内排序；V1-2R=`PASS_WITH_LIMITATION`，数据=`DATA_READY_WITH_LIMITATIONS`，V1-3=`LOCKED`，核心 Idea=`NOT_EVALUATED`，当前执行任务=`NONE`。

当前研究主线是：在合法 FOCAL 内预测节点级剩余代价，并在价值候选带内使用累计路径冲突选择。旧 APG/PPO 原语排序方案保留为 `HISTORICAL / SUPERSEDED` 工程证据，不决定当前方法或任务顺序。

## 0. 打开本文件夹后先做什么

新的 Agent 必须按以下顺序阅读：

1. `AGENTS.md`：执行纪律，必须遵守。
2. `docs/07_FROZEN_RESEARCH_CONTRACT_V1.md`：当前方法、边界和证据合同。
3. `docs/08_ENGINEERING_STAGES_AND_ACCEPTANCE_GATES.md`：R0–R9 工程阶段。
4. `docs/09_TIERED_PUBLICATION_EXPERIMENT_MATRIX.md`：分层投稿实验矩阵。
5. `docs/11_CURRENT_PROJECT_STATE_AND_NEXT_GATE.md`：当前权威状态快照和唯一下一步约束。
6. `TASKS.md`：当前任务清单；顶部没有任务卡时不得自行执行。
7. `PROJECT_STATUS.md`：当前 Gate、历史证据和最近命令。
8. `docs/01`–`docs/06`：旧 MVP、文献和历史接口，仅保留证据；冲突时不得覆盖当前权威状态。

当前没有已授权的执行任务。候选路线仅为 G0 最小数据前置核验 → G1 最小离线学习 Gate → 若离线有信号再进入 G2 最小在线 FOCAL Gate；这些路线尚未授权，不得自行启动。

## 当前状态框

| 项目 | 状态 |
|---|---|
| 当前研究主线 | 节点级剩余代价 Value-only + 合法 FOCAL 内排序 |
| R0 | `PASS` |
| V1-1 | `PASS` |
| V1-2R | `PASS_WITH_LIMITATION` |
| 数据可用性 | `DATA_READY_WITH_LIMITATIONS` |
| V1-3 | `LOCKED` |
| 核心 Idea | `NOT_EVALUATED` |
| 当前执行任务 | `NONE` |

## 1. 本项目的一句话定义

在动力学多机器人冲突搜索中学习跨父节点可比较的节点级剩余代价残差；学习只影响 FOCAL 内部选择，价值接近时再按累计路径冲突选择，不参与成员资格、安全判定或永久剪枝。

## 2. MVP 最终展示

- 4～16 个圆盘机器人；
- 二维静态障碍地图；
- 每个机器人有起点、终点、速度和加速度；
- 连续时间轨迹动画；
- 静态障碍避碰和机器人间避碰；
- 对比 Anchor、非学习 FOCAL 控制组和后续 Value-only 方法；APG/PPO 仅作为历史基线；
- 输出规划时间、低层扩展数、CT 节点数、成功率、SoC、makespan、最小安全距离和 fallback 率。

## 3. 当前核心研究问题

> 在 CBS/EECBS 风格的多机器人动力学冲突搜索中，训练一个跨父节点可比较的节点级剩余代价模型，并仅在合法 FOCAL 内调整展开顺序，能否在不降低成功率、安全性和路径质量的前提下减少搜索工作量？

当前尚未评估 Value-only 离线信号、在线 FOCAL 信号、相对 Geometry/ConstraintRisk 的收益或两区潜力，因此不得写成已验证 Idea。

## 4. 当前边界与历史工程证据

当前方法只允许模型影响合法 FOCAL 内的节点选择；模型不决定 FOCAL 成员资格、不永久剪枝、不判定安全或无解，异常时回退到确定性非学习排序。

下列 APG/PPO 内容属于 `HISTORICAL / SUPERSEDED` 工程证据，可用于理解已有代码、训练失败和公平性问题，不属于当前核心方法：

MVP 默认采用 Python 完成自己的最小系统，而不是一开始直接修改 EECBS 或 db-CBS 的大型 C++ 工程。原因是：

- Python 更容易验证自动微分、损失和策略输出；
- 能在同一实现里公平比较“无学习 / PPO / APG”；
- db-CBS、db-LaCAM、EECBS 保留为外部真实基线；
- Idea 成功后，再把训练好的策略导出到 C++ 或替换为 EECBS 高层。

项目暂定名称：`DiffGuide-CBS`。

## 历史工程证据：T200 策略张量契约

`PolicyObservation` 为显式批量接口，包含当前状态 `[B,4]`、相对目标
`[B,4]`、九点局部圆盘净空 `[B,9]`、时空约束特征 `[B,M,5]` 和
padding mask `[B,M]`。策略动作 `PrimitiveScoreAction.scores` 的形状为
`[B,N]`：第 `i` 列始终对应 `primitive_id == i`，分数越高越先检查。
稳定降序排序在同分时优先较小 ID，并返回全部 `N` 个原语。该动作是原语
评分而非连续加速度；低分原语不会被删除，约束特征截断也不会改变交给
碰撞检测和完整搜索的原约束列表。T200 未实现 APG、PPO 或搜索接入。

## 历史工程证据：T201 闭环可微 APG rollout

`APGPrimitivePolicy` 使用 `Linear-Tanh-Linear-Tanh-Linear` MLP，将 T200
flatten observation 映射为全部 `N` 个固定运动原语的 raw scores。训练
rollout 以 temperature Softmax 得到 `[B,N]` 权重，并将完整
`[N,P,2]` 原语控制张量凸组合为 `[B,P,2]` 软控制。

`APGRollout` 重复执行 `H` 次“重建当前观察—评分—软混合—双积分器传播”，
输出 `[B,H*P+1,4]` 状态及完整的 scores、weights、controls 和观察历史。
软控制通常不等于任何真实离散原语，只用于保持 BPTT 梯度；真实搜索仍
使用完整离散原语库。T201 没有正式损失、optimizer、训练或搜索集成。

## 历史工程证据：T202 可微 APG 损失

`APGLoss` 在 T201 rollout 上计算六个零维可微组件：终端位置/速度目标误差、
T103 SDF 静态净空软铰链、闭区间时空圆禁区软铰链、软控制能量、相邻微步
控制差和二维速度/加速度越界。`APGLossConfig` 显式保存六个非负权重及
softness，不进行自动权重归一化或自适应调整。

静态与动态惩罚使用数值稳定的 `softplus(z/beta)*beta`。这些损失是训练
信号，不替代 T104/T105 的独立连续安全检查；硬边界 T201 rollout 的
boundary loss 通常为零。T202 没有 optimizer、参数更新、curriculum、
训练、PPO 或搜索集成。

## 历史工程证据：T203 短视界 curriculum 与梯度裁剪

`APGCurriculum` 将零起始的 update index 确定性映射到严格递增的 decision
horizon；名义调度结束后保持最终视界，不持有隐式更新状态。`APGRollout.forward`
可按单次调用覆写视界，默认行为仍使用 T201 配置。

`clip_apg_gradients` 在完整 APG 参数集合上计算二范数并使用一个全局系数裁剪；
它先检查全部已有梯度，拒绝非有限值和稀疏梯度，且不创建 optimizer、不更新参数。
T203 仅提供训练稳定性基础设施，没有任务数据集、训练循环、PPO 或搜索集成。

## 历史工程证据：T204 APG Task Set v1

固定数据位于 `data/apg_tasks/v1/`：train 256、validation 64、test 128，
每个 split 均衡包含 open space、static obstacle、time forbidden 和 mixed
high conflict。三个 split 使用独立 seed `20401/20402/20403`，canonical
JSONL、地图和 manifest 均带 SHA-256。

全部任务只用无学习 Motion-Primitive A* 做可解性筛选和独立审计；Oracle
轨迹与控制不进入任务数据，也不构成 imitation 标签。T204 evaluator 以目标
位置/速度达标、T104 静态连续安全、T105 时空安全和动力学边界的联合条件定义
成功。本阶段没有 optimizer、backward 或参数更新。

## 历史工程证据：T205 APG 训练状态

T205 已实现 Adam trainer、短视界 curriculum、全局梯度裁剪、validation-only
checkpoint/config 选择、一次性 test 评估和均匀随机离散原语基线。由于 CPU
运行约束，正式预算在 test 前统一冻结为每 run 80 updates。

本轮平均 validation loss 显著下降，但 APG 和随机控制在联合安全成功标准下的
test 成功率均为 0。因此 T205 状态为 `BLOCKED_MODEL_QUALITY`，不能标记完成，
也不能启动 PPO。完整失败证据保存在 `artifacts/t205/`。

## 5. 环境建议

默认开发环境：WSL2 或原生 Ubuntu 22.04。Python MVP 与 C++ 外部基线必须分开建环境，不要把全部依赖装进一个环境。

初始化：

```bash
bash scripts/bootstrap_third_party.sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-mvp.txt
pytest -q
```

首次初始化后，把 `third_party/THIRD_PARTY_COMMITS.txt` 提交到自己的仓库，用于固定外部代码版本。
