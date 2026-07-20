# T206 PPO evidence

本目录记录 T206 普通 PPO baseline 的基线、预注册、九个正式训练 run、
validation-only 选择、一次性 final holdout、随机策略及 APG/PPO 并列结果。

训练只读取 APG Task Set v1 的 train；模型选择只读取 validation。原 test
不参与，APG Final Holdout v1 未重新生成，且只允许在冻结选择后访问一次。
