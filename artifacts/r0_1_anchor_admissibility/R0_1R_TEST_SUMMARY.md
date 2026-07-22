# R0-1R 测试摘要

- R0-1/R0-1R 定向测试：14 passed，包含 8 个 R0-1 测试和 6 个新增复核测试。
- 搜索与 T108 回归：26 passed。
- 扩展 Oracle：13 个配置，128014 个检查状态；857 个有限代价状态，780 个有限非目标状态，77 个目标状态，127157 个不可行状态。
- 十个分层覆盖：`position_only=188`、`velocity_only=28`、`both_active=564`、`nonzero_goal_velocity=242`、`near_position_tolerance_boundary=190`、`near_velocity_tolerance_boundary=503`、`near_speed_limit=80`、`opposite_velocity_direction=156`、`requires_accelerate_then_decelerate=454`、`near_horizon_but_feasible=148`。
- 全部有限状态 `h_A <= J* + 1e-9`；过估计反例 0；最大过估计 `0.0`；最小 slack `0.0`，最小 slack 状态已写入 `ORACLE_WORST_CASES.json`。
- 完整测试：525 passed，7 skipped；相对 R0-1 的 519 passed 增加 6 个性质测试，无新增失败或跳过。
- `compileall` 通过。
