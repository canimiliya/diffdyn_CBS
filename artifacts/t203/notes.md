# T203 notes

- 课程按零起始 update index 和左闭右开区间选择阶段；调度结束后保持最终视界。
- 演示执行 0 至 8 共九个 update，因此包含一个调度完成后的最终阶段样本。
- 每个 update 仅执行 `grad=None`、rollout、loss、backward 和全局梯度裁剪。
- 未创建 optimizer，未执行参数更新；演示前后参数逐元素相同。
- 梯度裁剪是训练稳定性机制，不代表损失已下降或策略已经训练。
- 未建立 T204 数据集，未实现 T205 训练、PPO、搜索集成或 CBS。
- 第三方仓库保持只读；K-CBS 的实际锁定目录名为
  `third_party/Kinodynamic-Conflict-Based-Search`。
