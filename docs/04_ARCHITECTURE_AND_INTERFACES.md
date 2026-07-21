# 架构与接口规范

> **历史接口提示（2026-07-22）：**本文件记录已实现的旧 APG/PPO 张量接口和历史架构。当前节点残差、FOCAL、标签和冲突选择合同以 `07_FROZEN_RESEARCH_CONTRACT_V1.md` 与 `08_ENGINEERING_STAGES_AND_ACCEPTANCE_GATES.md` 为准；已有代码事实和测试证据继续有效。

## 1. 推荐目录

```text
src/diffguide_cbs/
├── core/
│   ├── types.py
│   ├── config.py
│   └── seed.py
├── dynamics/
│   └── double_integrator.py
├── collision/
│   ├── sdf.py
│   ├── static_collision.py
│   ├── dynamic_collision.py
│   └── validator.py
├── primitives/
│   ├── library.py
│   └── generator.py
├── search/
│   ├── kino_astar.py
│   ├── primitive_ranker.py
│   └── heuristics.py
├── cbs/
│   ├── constraints.py
│   ├── conflicts.py
│   ├── high_level.py
│   └── focal.py
├── learning/
│   ├── observation.py
│   ├── policy.py
│   ├── apg_trainer.py
│   ├── ppo_env.py
│   ├── losses.py
│   └── export.py
├── scenarios/
│   ├── generator.py
│   ├── movingai.py
│   └── splits.py
├── experiments/
│   ├── runner.py
│   ├── metrics.py
│   └── statistics.py
└── visualization/
    ├── animate.py
    └── plots.py
```

## 2. 核心数据结构

```python
@dataclass(frozen=True)
class State2D:
    px: float
    py: float
    vx: float
    vy: float
    t: int

@dataclass(frozen=True)
class Control2D:
    ax: float
    ay: float

@dataclass
class Trajectory:
    states: list[State2D]
    controls: list[Control2D]
    cost: float

@dataclass(frozen=True)
class SpaceTimeConstraint:
    agent_id: int
    center_x: float
    center_y: float
    radius: float
    start_step: int
    end_step: int

@dataclass(frozen=True)
class Conflict:
    agent_i: int
    agent_j: int
    start_step: int
    end_step: int
    x: float
    y: float
    required_radius: float
```

实际训练使用张量批次，不要在 rollout 内反复构造 dataclass；dataclass 用于搜索、日志和文件接口。

## 3. 动力学接口

```python
class DifferentiableDynamics(Protocol):
    def step(self, state: torch.Tensor, action: torch.Tensor) -> torch.Tensor: ...
    def rollout(self, state0: torch.Tensor, actions: torch.Tensor) -> torch.Tensor: ...
```

张量约定：

- state shape: `[batch, 4]`；
- action shape: `[batch, 2]`；
- rollout actions: `[batch, horizon, 2]`；
- rollout states: `[batch, horizon + 1, 4]`。

禁止在 `step` 中使用 Python for 循环处理 batch。

## 4. 碰撞接口

```python
class CollisionChecker(Protocol):
    def trajectory_static_valid(self, trajectory, map_data) -> bool: ...
    def trajectory_constraints_valid(self, trajectory, constraints) -> bool: ...
    def first_pair_conflict(self, traj_i, traj_j, radii) -> Conflict | None: ...
```

内部训练损失可以使用可微 SDF；最终验证必须使用独立几何检查。

## 5. 原语接口

```python
@dataclass
class MotionPrimitive:
    primitive_id: int
    controls: np.ndarray      # [L, 2]
    relative_states: np.ndarray  # [L+1, 4]
    duration_steps: int
    nominal_cost: float
```

原语必须由同一个双积分器生成，不能手写终点后忽略中间轨迹。

## 6. 学习策略接口

```python
class GuidancePolicy(nn.Module):
    def forward(self, observation: torch.Tensor) -> torch.Tensor:
        """Return preferred normalized acceleration in [-1, 1]^2."""
```

### T200 固定策略张量契约

T200 用下面的原语评分契约取代上方早期草案中的二维连续加速度输出；后续
APG、PPO 与固定启发式必须共享这一契约：

```text
ego_state           [B,4]     = [px, py, vx, vy]
goal_delta          [B,4]     = [goal_px-px, goal_py-py, goal_vx-vx, goal_vy-vy]
local_sdf           [B,9]     = 中心、上、下、左、右、左上、右上、左下、右下
constraint_features [B,M,5]   = [dx, dy, radius, start-t, end-t]
constraint_mask     [B,M]     = True 表示真实约束，False 表示零 padding
scores              [B,N]
ranking             [B,N]
```

圆盘净空为 `point_sdf - robot_radius - safety_margin`。约束超出 `M` 时，
先排除已经结束的约束，再依次按较早开始时间、较近圆心、较小 agent ID
和原输入顺序确定性选取。截断只限制策略可见信息，不修改完整约束列表，
后者仍由 T105 和搜索器检查。

动作列与固定库严格映射为 `primitive_id == score column`。分数越高越先
检查；完整排序采用稳定降序，同分时较小 primitive ID 优先。排序必须包含
每个原语恰好一次，学习策略不得通过 top-k、mask 或低分删除任何合法动作。
T200 只定义接口，不包含策略网络、训练或搜索集成。

### T201 APG 闭环可微 rollout

策略输入是 T200 的 `[B,F]` flatten observation，MLP 输出 raw primitive
scores `[B,N]`，不在策略内部执行 Softmax 或离散排序。rollout 使用

```text
weights = softmax(scores / temperature)       [B,N]
primitive_controls                            [N,P,2]
mixed_controls = einsum("bn,npd->bpd", ...)   [B,P,2]
```

其中所有 `N` 个原语均参与归一化与凸组合。配置的 decision horizon 为
`H`、每个原语的微步数为 `P`，因此总微步数为 `T=H*P`。输出包括：

```text
states             [B,T+1,4]
decision_states    [B,H+1,4]
controls           [B,T,2]
primitive_scores   [B,H,N]
primitive_weights  [B,H,N]
flat_observations  [B,H,F]
time_steps         [B,T+1]
```

每个决策步都从新状态和新时间重建 goal delta、九点 SDF 及相对约束时间。
BPTT 路径为最终测试标量，经双积分器、软控制、Softmax、raw scores 和
观察回到策略参数及初始状态。软混合控制不一定是一个真实离散原语，也不
作为搜索输出；T202 才定义正式损失，T300/T301 才把分数用于离散搜索排序。

### T202 六类可微损失

设 `soft_hinge(z; beta) = softplus(z / beta) * beta`。六个组件为：

```text
goal       = mean(||pT-pg||² + goal_velocity_scale * ||vT-vg||²)
obstacle   = mean(soft_hinge(-static_clearance; obstacle_softness)²)
dynamic    = sum(active * soft_hinge(-dynamic_clearance; dynamic_softness)²)
             / max(sum(active), 1)
control    = mean(||u||²)
smoothness = mean(||u[t]-u[t-1]||²)，T<2 时为可微零
boundary   = mean(ReLU(||v||-vmax)²) + mean(ReLU(||u||-amax)²)
```

动态 active mask 同时要求 constraint mask 为真，且 rollout 整数时间位于
闭区间 `[start_step,end_step]`。`M=0` 或没有 active constraint 时 dynamic
loss 和 minimum dynamic clearance 均约定为有限零标量。动态禁止半径已是
机器人中心完整禁区，不重复加 robot radius。

总损失严格为六个配置权重与对应组件的乘积之和，不自动归一化权重，也不
使用 running statistics 或 adaptive weighting。静态项使用 T103 可微 SDF；
T104/T105 bool 检查只用于损失计算后的独立安全验证。由于 T201 硬投影速度
且软控制位于原语凸包，真实 rollout 的 boundary loss 通常为零；人工越界
数据仅用于单元测试。T203 才定义 curriculum，本阶段没有 optimizer、参数
更新或训练结论；T300/T301 才接入搜索排序。

策略观察不包含原语 ID；输出列按固定库 primitive ID 对齐为 raw scores。

### T203 短视界课程与全局梯度裁剪

课程配置由严格递增的 `(decision_horizon, num_updates)` 阶段组成。update index
采用零起始、左闭右开阶段区间；超过全部名义更新数后继续使用最终阶段，且
`stage_update_index` 继续增长。课程对象不保存当前阶段或更新计数。

rollout 的 `decision_horizon` 关键字参数只影响当前前向传播，不修改
`APGRolloutConfig`。梯度裁剪对所有非空参数梯度联合计算 L2 范数，并通过
`torch.nn.utils.clip_grad_norm_` 施加单一比例；无梯度和全零梯度是合法输入，
非有限或稀疏梯度在任何修改前失败。该接口不清空梯度、不创建 optimizer、
不执行参数更新。

### T204 任务集、批量整理与独立评估

`APGTaskSet` 固定保存不可变地图及 train/validation/test 任务 tuple；
canonical IO 使用 UTF-8 JSON/JSONL 和 SHA-256 manifest。batch collator
只合并相同地图、机器人半径及安全裕量的任务，约束 padding 为零并由 bool
mask 标识。无状态 sampler 先按地图分组，再由局部 RNG 提供 epoch 级确定顺序。

`APGTaskEvaluator` 不调用 A* 或 fallback，而是对固定 horizon rollout 使用
T104、T105、目标容差和动力学边界作联合判定。T103 SDF 最小采样净空仅是
辅助指标，不替代连续碰撞真值。

### T205 APG trainer 与评估隔离

`APGTrainer` 缓存每张 train/validation 地图的 SDF、observation builder、
rollout、loss 和 evaluator；共享一个 20,997 参数策略。每步严格执行
zero-grad、curriculum rollout、T202 loss、backward、全局裁剪和 Adam step。
Trainer 源码不访问 task set 的 test split。

Checkpoint 只按 validation success、goal reach、position error、loss 和较早
update 的固定顺序选择。独立 test 脚本在冻结选择后加载三个 validation-best
checkpoint；随机基线使用 hard discrete primitive，不调用 policy 或搜索。

## 7. 原语排序接口

```python
class PrimitiveRanker(Protocol):
    def rank(
        self,
        node_state: State2D,
        goal_state: State2D,
        constraints: list[SpaceTimeConstraint],
        other_trajectories: list[Trajectory],
        primitives: list[MotionPrimitive],
    ) -> list[int]:
        """Return every primitive id exactly once, in preferred order."""
```

强制测试：返回列表长度等于合法原语数量，且集合完全相同。任何丢失或重复都视为 bug。

## 8. 低层搜索接口

```python
class LowLevelPlanner(Protocol):
    def plan(
        self,
        start: State2D,
        goal: State2D,
        constraints: list[SpaceTimeConstraint],
        other_trajectories: list[Trajectory],
        ranker: PrimitiveRanker,
    ) -> PlanResult: ...
```

`PlanResult` 至少包含：成功、轨迹、运行时间、扩展数、生成数、fallback 次数、失败原因。

## 9. 高层 CBS 接口

```python
@dataclass(order=True)
class CTNode:
    priority: float
    constraints_by_agent: dict[int, list[SpaceTimeConstraint]]
    trajectories: dict[int, Trajectory]
    total_cost: float
    depth: int
```

高层流程：

1. 每个机器人独立规划；
2. 检测最早冲突；
3. 无冲突则返回；
4. 对两个机器人分别生成子节点；
5. 子节点只重规划被约束的机器人；
6. 无解子节点丢弃；
7. 继续 OPEN/FOCAL。

## 10. 配置与可复现

所有实验配置必须序列化为 YAML，并保存到结果目录：

```text
runs/<date>/<experiment>/<seed>/
├── config.yaml
├── git_commit.txt
├── environment.txt
├── metrics.json
├── trajectories.npz
├── stdout.log
└── model.pt
```

## 11. 测试文件

```text
tests/
├── test_double_integrator.py
├── test_static_collision.py
├── test_dynamic_collision.py
├── test_constraints.py
├── test_primitives.py
├── test_kino_astar.py
├── test_ranker_completeness.py
├── test_apg_gradient.py
├── test_cbs_branching.py
└── test_end_to_end_small.py
```

最关键测试：

- `test_apg_gradient.py`：目标在右侧时，初始零速状态下，梯度更新后策略的 $a_x$ 倾向增大；
- `test_ranker_completeness.py`：APG/PPO/启发式排序均不丢失原语；
- `test_end_to_end_small.py`：两个机器人交换位置，最终独立验证无碰撞。
