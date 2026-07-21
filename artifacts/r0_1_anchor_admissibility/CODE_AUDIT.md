# R0-1 代码审计

## 真实实现位置

- 目标判定与启发式：`src/diffguide_cbs/search/motion_primitive_astar.py` 的 `_goal_reached`、`_goal_residuals`、`_heuristic`。
- 状态键：同文件 `_state_key`；位置和速度量化，时间 `t` 精确保留。
- 边代价：同文件 `plan` 中的 `edge_cost`，等于 `primitive_steps * dynamics.dt`。
- 有限时域：同文件 `plan` 中的 `child_t - start.t > config.max_time_steps`；本任务将其记录为 `H_plan` 映射。
- 动力学：`src/diffguide_cbs/dynamics/double_integrator.py` 的 `step`、`clamp_action`、`clamp_velocity` 和 `rollout`。
- 原语库：`src/diffguide_cbs/primitives/fixed_library.py` 的 `FixedMotionPrimitiveLibrary`；当前 `levels=1` 生成 5 个原语，每个原语 2 个恒定控制微步。
- 静态碰撞：`src/diffguide_cbs/collision/static_collision.py` 的连续分段检查。
- 时空硬约束：`src/diffguide_cbs/collision/dynamic_collision.py` 的闭时间区间分段检查和终点等待语义。

## 发现与修复

旧 Anchor 直接使用 `||p-p_g||/vmax` 和 `||v-v_g||/amax`，没有扣除目标位置/速度容差；因此目标区域边界内可能产生正启发式。进一步审计发现位置更新先使用未裁剪恒加速度公式、速度仅在步末投影，直接除以 `vmax` 还会在速度接近上界时过估计。R0-1 新增共享 `_goal_residuals`，并使用 `v_bar=vmax+0.5*a_bar*dt` 作为位置传播有效速度上界、`a_bar` 作为速度变化上界；目标判定和启发式使用同一残差语义。

## 未修改内容

- 未修改动力学、原语库、静态碰撞、时空碰撞、学习模型、APG/PPO、FOCAL、CBS、数据集或训练代码。
- 未使用原语数量、原语 ID、节点 ID、搜索预算、随机数或墙钟时间计算 Anchor。
- 13 原语没有参与本轮验收。
