# V1-1 Anchor A* 接口审计

## OPEN

- 生产 OPEN 使用 `heapq`，键为 `(heuristic_weight * h_A + g, h_A, g, node_id)`。
- `node_id` 单调递增，兼作确定性插入序号和最终 tie-break。
- `BestLabelStore` 通过 `(g, C_path, generation)` 判断当前有效标签；旧标签保留在节点表中但在 pop 前被识别为 stale。
- Anchor pop 后先做 stale 判断，stale 节点不 `CLOSED`、不扩展；有效节点才标记 CLOSED。
- 同一状态键允许旧节点留在 OPEN 物理容器中，但只有当前标签可进入有效 OPEN。

## 节点生命周期

```text
生成 → 静态/时空合法性检查 → duplicate/label 更新 → OPEN
→ 从 Anchor 或 FOCAL 选择 → stale/CLOSED 检查 → 扩展
```

V1-1 只替换“从当前有效 OPEN 中选择哪个节点”，不改变上述生命周期、合法性检查、状态键、duplicate、stale、reopen 或终止规则。

## Anchor 行为

- `f_A` 在 V1 FOCAL 模式中固定为 `g + h_A`；FOCAL 配置拒绝 `heuristic_weight != 1`。
- `h_A` 和目标残差复用当前 `_goal_residuals` 与 `_heuristic`。
- 边代价保持 `primitive_steps * dt = 1.0 s`。
- 当前 5 原语、`H_plan`、`max_expansions`、墙钟预算、成功/失败/截断原因均保持不变。
- `search_mode=anchor` 继续使用原始堆键，A0 行为回归通过。
