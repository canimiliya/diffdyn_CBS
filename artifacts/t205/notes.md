# T205 notes

- 原始预注册预算为每 run 4000 updates。CPU 运行约束在首次 test 前统一冻结为
  80 updates：H=4/8/16/32 分别为 10/10/20/40；A/B 和三个 seed 预算相同。
- Config A/B、三个 seed 和 checkpoint 选择均在读取 test 前完成。
- `apg_a` 由固定 validation 聚合规则选中；冻结选择文件未在 test 后修改。
- Test 只执行一次，没有 backward、optimizer step、参数更新或 A* fallback。
- 平均 validation loss 下降超过 10%，最终 H=32 训练窗口 loss 下降。
- APG 与随机控制 test 成功率均为 0；APG 未达到 10%，未领先 5 个百分点，
  也没有两个 family 优于随机，因此状态为 `BLOCKED_MODEL_QUALITY`。
- T205 保持未完成，未启动 T206，未实现 PPO 或搜索排序。
