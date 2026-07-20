# T204 notes

T204 建立固定版本的 APG Task Set v1。

训练、验证和测试任务由不同 seed 生成，内容签名完全分离。所有任务经过无学习
Motion-Primitive A* 可解性审计。Oracle 仅用于筛选任务，不向 APG 提供轨迹或
控制监督。

任务集包含 `open_space`、`static_obstacle`、`time_forbidden` 和
`mixed_high_conflict`。time/mixed 的无约束参考轨迹均真实违反新增时空约束。

测试成功由目标到达、T104 静态连续安全、T105 时空安全和动力学边界共同决定。
T103 SDF 净空仅作为辅助指标。

为保守复用 T108 已验证基线，正式地图使用 0.25 m resolution、40×24 cells；
这与任务卡中 0.5 m、16–24×12–20 的建议范围不同，但动力学、原语、半径和
最大 horizon 均保持正式契约，且该差异不降低任何强制验收项。

T204 未创建 optimizer，未执行 backward，未更新参数，未启动 T205 训练。
