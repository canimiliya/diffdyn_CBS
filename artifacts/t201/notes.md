# T201 说明

T201 实现闭环、可微的 APG rollout。

策略输出全部固定原语的 raw scores。训练 rollout 使用 Softmax 对全部原语
控制序列做可微凸组合。软混合控制不等同于离散原语，也不作为搜索结果。
每个决策步根据新状态和新时间重新构造观察。梯度通过观察、策略、Softmax、
控制和双积分器反向传播。

T201 未实现目标、障碍、动态机器人、控制、平滑或边界正式损失。演示中的
smoke scalar 只验证 backward，不是训练目标，也不能证明策略已经学会规划
或避障。未实现 optimizer、训练循环、curriculum、PPO、top-k、动作删除或
搜索集成。

没有新增第三方依赖或修改第三方源码。锁定 manifest 中 K-CBS 的实际目录
是 `third_party/Kinodynamic-Conflict-Based-Search/`，清洁性检查使用该
实际目录；任务卡示例中的 `third_party/K-CBS/` 不存在。
