# MVP 实验协议

> **历史方案提示（2026-07-22）：**本文件保存旧 APG/PPO MVP 实验协议。当前投稿证据与实验门以 `07_FROZEN_RESEARCH_CONTRACT_V1.md`、`08_ENGINEERING_STAGES_AND_ACCEPTANCE_GATES.md` 和 `09_TIERED_PUBLICATION_EXPERIMENT_MATRIX.md` 为准；旧任务集和结果仍作为历史证据保留。

## APG Task Set v1

- 固定 split：train 256、validation 64、test 128；固定 seed 分别为
  `20401`、`20402`、`20403`。
- 每个 split 等量包含 `open_space`、`static_obstacle`、`time_forbidden`
  和 `mixed_high_conflict`；后两类占 50%。
- task content signature 使用地图内容、起点、目标、机器人半径、安全裕量和
  时空约束的 canonical JSON SHA-256，不包含 task ID、split、路径、时间戳
  或 Oracle 指标。三个 split 的签名集合严格不相交。
- 所有正式任务经无学习 Motion-Primitive A* 筛选，参考解不超过 32 个
  decision step；Oracle 轨迹和控制不进入 canonical 数据或策略观察。
- evaluator 成功要求目标位置和速度达标、T104 静态连续安全、T105 时空安全
  和动力学边界同时成立。
- validation 仅用于模型选择，test 仅用于最终报告。训练过程中只能查看
  train 和 validation 指标；test 指标不得用于调整 loss 权重、学习率、
  训练步数或选择 checkpoint。T205 不得重新采样或改写 test 集。

## T205 训练与一次性 test 协议

Config A/B 使用同一网络、损失、数据、batch size、curriculum 预算和三个训练
seed。训练只消费 train；validation 在 H=32 下选择 checkpoint 和配置；选择
冻结后才允许一次性读取 test。随机基线在全部五个离散原语上均匀采样十次，
不观察目标或障碍。

本次 CPU 预算在首次 test 前从每 run 4000 updates 统一缩减为 80 updates。
Test 后不允许调整学习率、损失权重、预算、checkpoint 或成功标准。本轮模型
质量门失败，因此结果只能解释为短预算下训练管线有效但策略质量不足。

## 1. 要回答的四个问题

1. 可微分动力学 APG 是否比 PPO 更容易学会满足动力学和时空约束？
2. APG 输出用于运动原语排序后，是否减少低层搜索扩展？
3. 低层收益是否能传递到多机器人 CBS 的总时间和 CT 节点数？
4. 完整 fallback 是否能避免策略失败造成的伪无解？

## 2. 方法与基线

### 同构主基线

| ID | 方法 | 说明 |
|---|---|---|
| B0 | KinoA* Heuristic | 无学习，目标距离+风险固定排序 |
| B1 | KinoA* Random | 固定种子随机原语排序 |
| B2 | PPO-Guided KinoA* | PPO 控制方向给原语排序 |
| Ours | APG-Guided KinoA* | 可微分动力学 APG 给原语排序 |
| A1 | APG Direct | APG 轨迹直接执行，无搜索 fallback |
| A2 | APG No-Conflict | APG 不输入 CBS 时空约束 |
| A3 | APG Top-K Prune | 只保留 Top-K，用于证明永久剪枝的风险，不作为最终方法 |

### 外部真实基线

| 方法 | 角色 | 公平比较范围 |
|---|---|---|
| db-CBS | kinodynamic CBS 强基线 | 成功率、代价、轨迹质量；同机可补充时间 |
| db-LaCAM | 可扩展 kinodynamic 强基线 | 成功率、规模、代价；场景需匹配 |
| K-CBS | sampling-based kinodynamic 参考 | 可选，关注成功率和概率完备背景 |
| EECBS | 离散 bounded-suboptimal 参考 | 离散 SoC/makespan，不与连续动力学时间直接等价 |
| ORCA/RVO2 | 局部避碰工程参考 | 成功率、死锁、窄通道，不比较全局次优保证 |

## 3. 场景

### 3.1 单机器人约束重规划集

每个样本包含：地图、起点状态、目标状态、1～4 条其他机器人轨迹或时空禁区。

类型：

- Open：无障碍；
- Block：单个矩形障碍；
- Slalom：多障碍绕行；
- Corridor：窄通道；
- Crossing：移动障碍横穿；
- Head-on：对向会车约束；
- Time-window：同一位置在指定时间禁止进入；
- Mixed：随机组合。

建议生成：训练 20,000、验证 2,000、测试 5,000。测试集文件固定并提交，不允许训练时读取。

### 3.2 多机器人集

地图：

- `open-16x16`；
- `random-32x32`，障碍率 10%、20%、30%；
- `maze-32x32`；
- `warehouse-small`；
- `corridor-swap`；
- `cross-intersection`；
- `circle-swap`。

机器人数量：4、8、12、16。每个组合至少 30 个固定实例；困难场景建议 50 个实例。

## 4. 训练公平性

APG 与 PPO：

- 相同观察；
- 相同动作范围；
- 相同策略 MLP 层数和宽度；
- 参数量差异不超过 5%；
- 相同任务生成器；
- 相同训练随机种子集合；
- 相同总环境步数上限；
- 相同测试集；
- PPO 不能访问 APG 没有的隐藏信息，APG 也不能使用未来真实轨迹真值，除非该轨迹本来就是 CBS 提供的约束输入。

APG 可以获得动力学梯度；PPO 只能从采样回报获得梯度。这正是要测试的自变量。

## 5. 指标

### 5.1 学习层

- `candidate_success_rate`：APG/PPO rollout 到达目标且无约束违反；
- `goal_error`；
- `collision_penetration_integral`；
- `constraint_violation_count`；
- `control_energy`；
- `jerk_cost`；
- `samples_to_threshold`；
- `training_wall_clock`；
- `gradient_norm`、NaN 次数。

### 5.2 低层搜索

- 低层成功率；
- 节点扩展数；
- 生成节点数；
- 首个可行解时间；
- 总规划时间；
- fallback 触发率；
- APG Top-1/Top-3 原语命中率；
- 轨迹代价；
- 最小障碍距离。

### 5.3 多机器人

- 实例成功率；
- 总运行时间；
- CT 扩展数；
- 低层调用次数；
- 低层总扩展数；
- SoC；
- makespan；
- 最小机器人间距离；
- 连续碰撞验证结果；
- 超时比例；
- fallback 率。

## 6. 独立碰撞验证

规划器内部的碰撞检测不能作为最终真实性依据。结果保存后，必须由独立验证器以更细时间间隔重新采样，或使用解析的分段相对运动最小距离计算。

机器人 $i,j$ 在一个时间段内使用线性插值时，相对位置为：

$$
r(\tau)=r_0+v_r\tau.
$$

最小距离时刻：

$$
\tau^*=\operatorname{clip}\left(-\frac{r_0^\top v_r}{\|v_r\|^2},0,\Delta t\right).
$$

若 $\|r(\tau^*)\|<r_i+r_j+d_{margin}$，则判定碰撞。

## 7. 统计协议

- 训练随机种子：至少 5 个；
- 测试实例固定；
- 对同一实例使用 paired comparison；
- 主要报告中位数和 95% bootstrap CI；
- 成功率报告 Wilson CI；
- 扩展数和时间使用 Wilcoxon signed-rank 或配对 bootstrap；
- 失败和超时不能从统计中删除；
- 对失败实例，代价记为缺失，但成功率单独报告。

## 8. 主实验表

### 表 1：策略候选质量

APG vs PPO，按场景报告成功率、终点误差、碰撞积分、样本效率。

### 表 2：低层搜索

B0/B1/B2/Ours，报告扩展、时间、成功率、代价和 fallback。

### 表 3：多机器人端到端

KinoCBS-lite + 各种引导，报告成功率、CT 节点、总扩展、时间、SoC、makespan。

### 表 4：外部算法

与 db-CBS、db-LaCAM 在共同可运行场景上报告成功率、代价和规模。若语言和实现不同，wall-clock 只作为附加结果，并明确硬件与线程。

## 9. 必做消融

1. 去掉可微梯度，改为 PPO；
2. 去掉冲突条件输入；
3. 去掉动态机器人损失；
4. 去掉终端目标损失；
5. 不同 rollout horizon：4/8/16/32；
6. 不同 primitive 数量；
7. 去掉 fallback；
8. Top-K 永久剪枝；
9. 训练机器人数量与测试数量不同；
10. APG 推理时间计入与不计入搜索时间。

## 10. 结果判读

### 可以继续论文级研究

- APG 在多个高冲突类别稳定优于 PPO；
- APG 排序减少扩展，并能传递到端到端；
- 收益不是仅来自更大网络或未来信息；
- fallback 保持成功率；
- 与 db-CBS/db-LaCAM 相比至少在某个明确维度有竞争力。

### 需要修改 Idea

- APG 候选好，但排序没有减少搜索：修改评分、训练目标或策略调用位置；
- 低层有收益，CT 无收益：学习可能需要预测“减少未来冲突”的信息；
- 只在固定地图有效：增加地图随机化与局部坐标表达；
- APG 训练快但最终性能不佳：引入 SHAC 式短视界 critic，而不是直接堆 PPO 奖励。

### 应停止

- APG 与 PPO 在相同预算下无稳定差异；
- APG 推理开销大于节省的搜索时间；
- 约束软损失始终无法对应真实可行性；
- 收益依赖永久剪枝并显著降低成功率。
