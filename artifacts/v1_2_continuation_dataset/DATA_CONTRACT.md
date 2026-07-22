# V1-2 数据合同

本数据集只服务于早期 continuation 可行性验证，固定当前二维双积分器、5 个原语、`primitive_steps=2`、`dt=0.5`、边代价 `1.0`、目标容差、有限规划时域、状态键、duplicate/stale/reopen、静态障碍和圆形时空约束。

每条记录保留完整物理状态、目标、相对目标、时间、剩余预算比例、环境哈希、Anchor 分数、来源搜索信息和 continuation 结果。`J_star` 只允许在 A 类中出现；无效或未取得的字段使用 `null`。

正式划分为 train 180、validation 60、Frozen MVP Test 120 个任务；每个任务最多采样 12 个有效节点，当前配置目标为每任务 9 个样本，硬上限为 8,000 条去重节点样本。
