# R0-1 定向测试摘要

- 定向 Anchor 测试：8 passed。
- 原有 Motion-Primitive A* 与 T108 场景回归：26 passed。
- 独立 oracle：16 个场景、5186 个状态；69 个有限真实剩余代价状态、5117 个有限时域内不可行状态；0 个过估计反例。
- oracle 使用固定 5 原语、`primitive_steps=2`、`dt=0.5`，容差为 `1e-9`。
