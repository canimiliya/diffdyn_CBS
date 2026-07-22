# Continuation 搜索审计

Continuation 专家从采样节点的完整有效状态启动，使用当前 Anchor A*、当前 5 个原语、当前碰撞和硬约束检查。源搜索的 `g` 不再次计入 continuation 代价。

Anchor 首次弹出目标且未触发预算截断时标记 A；有有效上下界时标记 B；仅有 incumbent 时标记 C；预算截断标记 D；只有有效 OPEN 耗尽且无 incumbent 才标记 E。预算耗尽不得标记不可行。
