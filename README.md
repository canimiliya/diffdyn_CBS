# DiffGuide-CBS：可微分动力学强化学习引导的多机器人动力学规划（MVP）

## 0. 打开本文件夹后先做什么

新的 Agent 必须按以下顺序阅读：

1. `AGENTS.md`：执行纪律，必须遵守。
2. `docs/01_MVP_RESEARCH_PLAN.md`：完整研究与实现方案。
3. `TASKS.md`：当前唯一任务清单。
4. `docs/02_OPEN_SOURCE_REUSE_MAP.md`：需要下载、复现和借鉴的开源项目。
5. `docs/03_EXPERIMENT_PROTOCOL.md`：实验如何跑、如何判断 Idea 是否有效。
6. `docs/04_ARCHITECTURE_AND_INTERFACES.md`：代码模块和接口定义。
7. `docs/05_RISK_AND_DECISION_GATES.md`：遇到失败时如何停止、回退或改变方案。

在没有完成“基线复现”之前，不允许直接写复杂的新算法；在没有通过单机器人约束重规划测试之前，不允许接入多机器人 CBS；在没有证明 APG 比普通 PPO 或固定启发式更有用之前，不允许扩展 3D、ROS、Gazebo 或实机。

## 1. 本项目的一句话定义

在一个带障碍物的二维环境中，使用运动原语搜索生成满足双积分器动力学的轨迹；训练一个接收目标、障碍物和 CBS 时空冲突约束的可微分动力学策略，预测“更值得优先尝试的控制方向”，并用它给低层运动原语排序。策略只改变搜索顺序，不永久删除原语；预测失败时完整搜索继续执行。

## 2. MVP 最终展示

- 4～16 个圆盘机器人；
- 二维静态障碍地图；
- 每个机器人有起点、终点、速度和加速度；
- 连续时间轨迹动画；
- 静态障碍避碰和机器人间避碰；
- 对比原始搜索、PPO 引导和可微分动力学 APG 引导；
- 输出规划时间、低层扩展数、CT 节点数、成功率、SoC、makespan、最小安全距离和 fallback 率。

## 3. MVP 的核心研究问题

> 在相同的状态、动作、奖励、网络规模和搜索器下，利用已知可微分动力学直接反向传播的 APG 引导，是否比普通 PPO 引导或固定启发式更快地产生满足时空约束的搜索方向，从而减少低层节点扩展和端到端规划时间？

## 4. 关键工程选择

MVP 默认采用 Python 完成自己的最小系统，而不是一开始直接修改 EECBS 或 db-CBS 的大型 C++ 工程。原因是：

- Python 更容易验证自动微分、损失和策略输出；
- 能在同一实现里公平比较“无学习 / PPO / APG”；
- db-CBS、db-LaCAM、EECBS 保留为外部真实基线；
- Idea 成功后，再把训练好的策略导出到 C++ 或替换为 EECBS 高层。

项目暂定名称：`DiffGuide-CBS`。

## T200 策略张量契约

`PolicyObservation` 为显式批量接口，包含当前状态 `[B,4]`、相对目标
`[B,4]`、九点局部圆盘净空 `[B,9]`、时空约束特征 `[B,M,5]` 和
padding mask `[B,M]`。策略动作 `PrimitiveScoreAction.scores` 的形状为
`[B,N]`：第 `i` 列始终对应 `primitive_id == i`，分数越高越先检查。
稳定降序排序在同分时优先较小 ID，并返回全部 `N` 个原语。该动作是原语
评分而非连续加速度；低分原语不会被删除，约束特征截断也不会改变交给
碰撞检测和完整搜索的原约束列表。T200 未实现 APG、PPO 或搜索接入。

## T201 闭环可微 APG rollout

`APGPrimitivePolicy` 使用 `Linear-Tanh-Linear-Tanh-Linear` MLP，将 T200
flatten observation 映射为全部 `N` 个固定运动原语的 raw scores。训练
rollout 以 temperature Softmax 得到 `[B,N]` 权重，并将完整
`[N,P,2]` 原语控制张量凸组合为 `[B,P,2]` 软控制。

`APGRollout` 重复执行 `H` 次“重建当前观察—评分—软混合—双积分器传播”，
输出 `[B,H*P+1,4]` 状态及完整的 scores、weights、controls 和观察历史。
软控制通常不等于任何真实离散原语，只用于保持 BPTT 梯度；真实搜索仍
使用完整离散原语库。T201 没有正式损失、optimizer、训练或搜索集成。

## T202 可微 APG 损失

`APGLoss` 在 T201 rollout 上计算六个零维可微组件：终端位置/速度目标误差、
T103 SDF 静态净空软铰链、闭区间时空圆禁区软铰链、软控制能量、相邻微步
控制差和二维速度/加速度越界。`APGLossConfig` 显式保存六个非负权重及
softness，不进行自动权重归一化或自适应调整。

静态与动态惩罚使用数值稳定的 `softplus(z/beta)*beta`。这些损失是训练
信号，不替代 T104/T105 的独立连续安全检查；硬边界 T201 rollout 的
boundary loss 通常为零。T202 没有 optimizer、参数更新、curriculum、
训练、PPO 或搜索集成。

## T203 短视界 curriculum 与梯度裁剪

`APGCurriculum` 将零起始的 update index 确定性映射到严格递增的 decision
horizon；名义调度结束后保持最终视界，不持有隐式更新状态。`APGRollout.forward`
可按单次调用覆写视界，默认行为仍使用 T201 配置。

`clip_apg_gradients` 在完整 APG 参数集合上计算二范数并使用一个全局系数裁剪；
它先检查全部已有梯度，拒绝非有限值和稀疏梯度，且不创建 optimizer、不更新参数。
T203 仅提供训练稳定性基础设施，没有任务数据集、训练循环、PPO 或搜索集成。

## T204 APG Task Set v1

固定数据位于 `data/apg_tasks/v1/`：train 256、validation 64、test 128，
每个 split 均衡包含 open space、static obstacle、time forbidden 和 mixed
high conflict。三个 split 使用独立 seed `20401/20402/20403`，canonical
JSONL、地图和 manifest 均带 SHA-256。

全部任务只用无学习 Motion-Primitive A* 做可解性筛选和独立审计；Oracle
轨迹与控制不进入任务数据，也不构成 imitation 标签。T204 evaluator 以目标
位置/速度达标、T104 静态连续安全、T105 时空安全和动力学边界的联合条件定义
成功。本阶段没有 optimizer、backward 或参数更新。

## T205 APG 训练状态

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
