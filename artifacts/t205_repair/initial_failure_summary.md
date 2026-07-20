# T205 initial blocked run

原始六个 run 使用每 run 80 updates 的缩减预算，validation loss 明显下降但
validation success 为 0。已消费的原 test 上，APG 与十次随机控制成功率均为
0；APG 未达到 10%、未领先 5 个百分点、也没有两个 family 胜出。

`artifacts/t205/` 完整保留且不会覆盖。T205-R1 的诊断、候选和 checkpoint
选择不得使用原 test；新的最终质量判断仅允许使用预先冻结的 final holdout。
