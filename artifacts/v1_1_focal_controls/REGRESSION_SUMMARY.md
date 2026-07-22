# V1-1 回归摘要

V1-1 保留原 Anchor A* 分支，并共享现有动力学、5 原语、状态键、边代价、硬约束、碰撞检测、duplicate、stale、reopen、H_plan 和资源预算合同。

全量测试结果：`551 passed, 7 skipped`。未修改动力学、5/13 原语、Anchor 启发式、边代价、目标容差、状态键数学语义或学习模块。

`w=1 + AnchorCompatible` 在固定集上与 A0 的成功/失败、路径、代价、扩展数、碰撞检查数和 pop 序列一致。
