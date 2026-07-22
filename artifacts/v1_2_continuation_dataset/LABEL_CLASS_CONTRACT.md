# A/B/C/D/E 标签合同

| 类别 | 含义 | 允许字段 |
|---|---|---|
| A | 已证明最优 | `J_star`、`J_expert`、上下界、归一化残差 |
| B | 有效下界和可行上界 | `lower_bound`、`upper_bound`，不伪造 `J_star` |
| C | 只有可行上界 | `upper_bound`，不伪造 `J_star` |
| D | 预算截断 | 保留截断原因，不填写不可行值 |
| E | 有效 OPEN 耗尽后证明不可行 | 不填写有限代价 |

精确残差为 `(J_star - h_A) / B`，其中 `B=max(h_A,c_edge,epsilon_B)`；负残差超过容差即失败。
