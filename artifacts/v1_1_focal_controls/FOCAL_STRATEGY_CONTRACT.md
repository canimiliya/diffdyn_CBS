# V1-1 非学习策略合同

四个控制组只能选择当前合法 FOCAL 中的节点，不得修改动作合法性、碰撞、硬约束、duplicate、stale、reopen、预算或永久剪枝。

| 方法 | 选择键/规则 |
|---|---|
| FOCAL-FIFO | `(insertion_sequence, node_id)` |
| FOCAL-Random | 当前 FOCAL 按 `(state_key, g, C_path, node_id)` 稳定排序后，由显式局部 RNG 均匀抽取 |
| FOCAL-Geometry | `(S_geometry, h_A, insertion_sequence, node_id)`，几何分数复用 R0 目标残差和动力学上界 |
| FOCAL-ConstraintRisk | `(S_constraint, h_A, insertion_sequence, node_id)`，使用当前圆形时空硬约束的最小 clearance |
| AnchorCompatible | 测试专用键 `(f_A, h_A, g, node_id)` |

`ConstraintRisk` 只读取当前单机器人硬约束，不读取其他机器人轨迹、不读取 `C_path`、不预展开子节点、不调用网络。有效节点出现明显负 clearance 时触发合同错误。
