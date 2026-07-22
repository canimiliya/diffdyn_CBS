# 节点采样合同

来源搜索按 Anchor、FOCAL-FIFO、FOCAL-Random、FOCAL-Geometry、FOCAL-ConstraintRisk 五类分配，固定种子并保留来源运行信息。每个任务最多 12 个节点，当前每任务采样 9 个节点。

采样优先覆盖 `near_start`、`middle_depth`、`deep_search`、`near_focal_boundary`、`near_constraint`、`near_obstacle`、目标位置近但速度错误和位置速度均错误等层。stale、非当前标签和硬约束违规节点不得采样。
