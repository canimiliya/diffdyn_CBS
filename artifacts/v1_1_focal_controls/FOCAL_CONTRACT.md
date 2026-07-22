# V1-1 FOCAL 合同

对当前有效 OPEN 标签计算：

```text
f_A(n) = g(n) + h_A(n)
f_A_min = min f_A(n)
T_F = w * f_A_min
FOCAL = { n | f_A(n) <= T_F + epsilon_F }
```

`epsilon_F` 为

```text
8 * machine_epsilon * max(1, abs(f_A_min), abs(T_F))
```

它只用于浮点边界比较，不改变 `f_A_min` 或策略分数。每次 pop 前完整扫描当前有效 OPEN，排除 stale、已关闭旧标签和非有限 `f_A`；若有效 OPEN 为空，返回原搜索的 `open_exhausted` 语义。

生产实现允许重建 FOCAL，不使用隐藏增量缓存。每次 pop 记录有效 OPEN 大小、FOCAL 大小、`f_A_min`、阈值、`epsilon_F` 和选中节点；membership violation 必须为零。
