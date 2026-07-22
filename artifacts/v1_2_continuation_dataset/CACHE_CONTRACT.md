# 缓存合同

缓存键为 `effective_state_hash`，跨来源策略共享同一 continuation 查询。缓存内容包含标签、代价区间、终止原因、扩展数、运行时间、碰撞检查数、约束检查数、预算、commit 和生成配置哈希。

缓存键不包含 source node ID、source parent ID、来源策略、来源种子、wall-clock timeout、`max_expansions`、机器名或数据文件路径。更高预算不得覆盖已证明的 A 类结果。
