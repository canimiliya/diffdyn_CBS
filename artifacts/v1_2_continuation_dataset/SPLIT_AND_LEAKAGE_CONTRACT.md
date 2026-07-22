# 划分与泄漏合同

任务组完整进入单一 split。train、validation、test 通过 `effective_state_hash` 检查交集；该哈希包含物理状态、时间、目标、容差、`H_plan`、地图、约束、动力学、原语和量化配置，不包含 source node ID、父节点、来源策略、运行种子、预算或文件路径。

Pilot 只读取 train 任务；Frozen MVP Test manifest 在预算选择后冻结，test 结果不得参与预算、采样比例或任务选择。
