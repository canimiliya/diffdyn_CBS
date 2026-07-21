# 最小 Idea 验证版完整研究计划

> **历史方案提示（2026-07-22）：**本文件记录旧 APG/PPO 原语排序 MVP。当前研究方法与任务顺序已由 `07_FROZEN_RESEARCH_CONTRACT_V1.md`、`08_ENGINEERING_STAGES_AND_ACCEPTANCE_GATES.md` 和 `09_TIERED_PUBLICATION_EXPERIMENT_MATRIX.md` 取代；本文件仅保留历史工程依据。

## 1. 研究目标

本阶段不追求一次完成“EECBS + 多机器人 + 3D + 强化学习 + 实机”。唯一目标是验证下面的核心 Idea：

> 在多机器人动力学规划的低层约束重规划中，一个通过可微分动力学直接反向传播训练的冲突条件策略，能否比普通 PPO 或固定启发式提供更好的搜索方向，从而减少运动原语搜索扩展和总规划时间；同时通过完整 fallback 保持基础搜索器的解空间不变。

如果该 Idea 在最小系统中无效，应停止继续扩大系统，而不是用更多模块掩盖无效结果。

## 2. 为什么 MVP 不直接从 EECBS C++ 开始

EECBS 官方实现非常适合离散 MAPF，但其低层基于网格状态时间搜索或 SIPP；把连续双积分器、运动原语、连续碰撞检测、Python 训练策略和 C++ 推理一次性接入，会同时引入四类未知错误。对于初次验证，无法判断性能变化来自算法还是工程实现。

因此采用三层策略：

1. **外部离散参考：**运行官方 EECBS，熟悉 MAPF 场景、输出、SoC、makespan 和 bounded-suboptimal 参数。
2. **外部动力学强基线：**运行 db-CBS 和 db-LaCAM，确认真实 kinodynamic planner 的能力边界。
3. **自己的可控 MVP：**使用 Python 实现一个仅支持二维双积分器的 KinoCBS-lite/ECBS-lite，以保证 APG、PPO 和无学习版本完全同构、公平。

MVP 有效后，再将方法迁移到 db-CBS C++ 或 EECBS 高层。这样做不是回避 EECBS，而是先隔离变量。

## 3. 方法名称与一句话贡献

暂定名称：**DiffGuide-CBS**。

一句话贡献：

> 用 CBS 冲突约束条件化的可微分动力学策略预测局部控制方向，并把该方向转化为运动原语优先级；学习只排序、不剪枝，因此错误预测最多造成额外搜索，不直接造成伪无解。

## 4. 问题定义

环境为二维有界空间，包含静态障碍集合 $\mathcal O$。机器人 $i$ 为半径 $r_i$ 的圆盘，状态和控制为：

$$
x_{i,t}=[p_{x,i,t},p_{y,i,t},v_{x,i,t},v_{y,i,t}]^\top,
\qquad
u_{i,t}=[a_{x,i,t},a_{y,i,t}]^\top.
$$

离散时间双积分器：

$$
p_{i,t+1}=p_{i,t}+v_{i,t}\Delta t+\frac{1}{2}u_{i,t}\Delta t^2,
$$

$$
v_{i,t+1}=v_{i,t}+u_{i,t}\Delta t.
$$

约束：

$$
\|v_{i,t}\|\le v_{\max},\qquad \|u_{i,t}\|\le a_{\max}.
$$

静态安全约束：

$$
d(p_{i,t},\mathcal O)\ge r_i+d_{\mathrm{margin}}.
$$

机器人间安全约束：

$$
\|p_{i,t}-p_{j,t}\|\ge r_i+r_j+d_{\mathrm{margin}}.
$$

CBS 对单个机器人施加时空禁区：

$$
c=(\mathcal R_c,[t_c^s,t_c^e]),
$$

表示机器人在指定时间窗口不得进入区域 $\mathcal R_c$。

## 5. MVP 的学习模块到底做什么

### 5.1 不直接输出最终轨迹

策略不负责宣布“已经找到最终解”。它只给搜索器提供偏好。低层搜索仍然检查动力学、障碍、时空约束和目标条件。

### 5.2 策略输入

最小观察向量由以下内容组成：

- 当前速度 $v_t$；
- 目标相对位置 $p_g-p_t$；
- 目标相对速度 $v_g-v_t$，若目标速度为零则固定；
- 局部 $16\times16$ 或 $21\times21$ 障碍距离场；
- 最近 $K=2$ 或 $4$ 条时空约束：相对中心、起止时间、半径；
- 最近 $K$ 个其他机器人轨迹片段：相对位置、相对速度、预计冲突时间；
- 当前归一化时间或剩余 horizon。

第一版不使用 GNN。所有可变数量输入都固定为最近 $K$ 个，并用 mask 填充。

### 5.3 策略输出

策略输出连续加速度均值：

$$
\hat u_t=\pi_\theta(o_t),\qquad \hat u_t\in[-a_{\max},a_{\max}]^2.
$$

训练时可以使用确定性策略，或通过可重参数化高斯采样增强探索。MVP 优先使用确定性输出，降低不稳定性。

### 5.4 可微分 rollout

从当前状态开始滚动 $H$ 步：

$$
x_{t+h+1}=f(x_{t+h},\pi_\theta(o_{t+h})).
$$

整个 $f$ 用 PyTorch 张量实现，不允许在 rollout 中转 NumPy，不允许 `detach()`，除非到达预设的短视界边界。

### 5.5 损失函数

总损失：

$$
\mathcal L=
\lambda_g\mathcal L_{goal}+
\lambda_p\mathcal L_{progress}+
\lambda_o\mathcal L_{obs}+
\lambda_a\mathcal L_{agent}+
\lambda_c\mathcal L_{constraint}+
\lambda_u\mathcal L_{control}+
\lambda_s\mathcal L_{smooth}+
\lambda_b\mathcal L_{bound}.
$$

终点损失：

$$
\mathcal L_{goal}=\|p_H-p_g\|_2^2+\eta_v\|v_H-v_g\|_2^2.
$$

过程进展：

$$
\mathcal L_{progress}=\sum_{h=1}^{H}w_h\|p_h-p_g\|_2.
$$

静态障碍软损失：

$$
\mathcal L_{obs}=\sum_h \operatorname{softplus}\big(\kappa(d_{safe}-d_{obs}(p_h))\big)/\kappa.
$$

动态机器人与时空约束采用相同的安全裕度形式。控制和平滑损失：

$$
\mathcal L_{control}=\sum_h\|u_h\|_2^2,
\qquad
\mathcal L_{smooth}=\sum_h\|u_{h+1}-u_h\|_2^2.
$$

速度超限和边界超限使用 ReLU 平方惩罚。

### 5.6 APG 如何引导运动原语搜索

运动原语 $m$ 包含控制序列 $U_m=[u_m^0,\ldots,u_m^{L-1}]$ 和由动力学得到的状态序列。策略在搜索节点 $n$ 产生偏好控制序列 $\hat U_n$。原语评分：

$$
S(m\mid n)=
\alpha_u\sum_{l=0}^{L-1}\|u_m^l-\hat u_n^l\|_2^2+
\alpha_g d(p_m^{end},p_g)+
\alpha_r R_{risk}(m).
$$

按 $S$ 从小到大展开。关键要求：**所有合法原语最终都能被展开，不能只保留 Top-K。** Top-K 只能表示“优先区”，不能表示永久剪枝。

## 6. 为什么同时需要 APG、PPO 和搜索

- **APG：**利用已知动力学与可微安全损失直接得到低方差方向信息。
- **PPO：**作为严格的普通 model-free RL 对照，验证收益是否真的来自动力学梯度。
- **搜索：**保证候选必须通过精确动力学和碰撞验证，并在策略失误时回退。

APG 和 PPO 必须共享：观察、动作、网络宽度、任务分布、奖励/代价语义和测试集。差别只能是策略梯度来源。

## 7. 研究假设

### H1：候选质量

APG 在固定训练预算下，比 PPO 有更高的无碰撞候选率、更小的终点误差或更少的约束违反。

### H2：搜索效率

将 APG 用于原语排序后，比固定启发式、随机排序和 PPO 排序减少低层扩展数量。

### H3：端到端效率

在相同高层 CBS-lite 下，APG 引导降低总运行时间或提高超时内成功率，同时解代价不显著恶化。

### H4：fallback 稳定性

APG 预测失败时，完整搜索仍可找到与无学习版相同的可行解；学习模块不会制造伪无解。

## 8. 开发阶段与验收

### 阶段 A：外部项目复现

必须先完成：

- EECBS 官方小实例；
- APG 官方 CartPole 或 drone 最小训练；
- db-CBS 或 db-LaCAM 至少一个官方示例。

输出：`artifacts/reproduction/<project>/command.txt`、`stdout.log`、`commit.txt`、`notes.md`。

### 阶段 B：动力学与碰撞

实现并测试：

- 无控制时匀速；
- 恒定加速度解析解；
- 速度裁剪；
- 穿墙检测；
- 两机器人对向、追尾和十字交叉连续碰撞；
- 指定时刻进入禁区被拒绝。

### 阶段 C：无学习搜索

运动原语建议初始为 9 个加速度：

$$
(a_x,a_y)\in\{-a,0,a\}\times\{-a,0,a\}.
$$

每个原语持续 $L=3$～$5$ 个时间步。必要时增加半强度原语，但每次只改变一个参数。

A* 状态键包含离散位置、速度和时间。必须设置最大时间或最大扩展，防止无限等待。

### 阶段 D：APG 单独训练

训练课程：

1. 无障碍到目标；
2. 单静态障碍；
3. 随机静态障碍；
4. 单个移动圆盘；
5. 单时空禁区；
6. 多个轨迹约束组合。

只有上一课程达到阈值后才能进入下一课程。

### 阶段 E：PPO 公平基线

使用 Gymnasium 环境包装完全相同的任务。奖励为总损失的负值，并使用相同终止条件。网络参数量控制在 APG 的 $\pm5\%$。

### 阶段 F：搜索引导

比较四种顺序：

1. `heuristic`：目标距离和风险启发式；
2. `random`：固定种子随机排序；
3. `ppo`：PPO 控制相似度排序；
4. `apg`：可微分动力学策略排序。

### 阶段 G：多机器人 CBS-lite

高层节点包含：

- 每个机器人的约束列表；
- 每个机器人的当前轨迹；
- 总代价；
- 未解决冲突列表；
- CT 深度和统计数据。

每次选取最早连续冲突，生成两个子节点，分别给其中一台机器人施加时空禁区并调用低层重规划。

第一版用按总代价排序的 CBS。只有 CBS 稳定后，再加入 FOCAL 构造 ECBS-lite。

## 9. 默认参数

这些参数仅用于第一次跑通，不是最终最优参数：

```yaml
dynamics:
  dt: 0.1
  vmax: 1.5
  amax: 1.0
  primitive_steps: 4
training:
  rollout_horizon: 16
  batch_size: 256
  gradient_clip: 1.0
robot:
  radius: 0.25
  safety_margin: 0.05
search:
  max_low_level_expansions: 50000
  max_time_steps: 200
  ecbs_weight: 1.2
```

## 10. MVP 成功判据

Idea 判为“有效”，至少满足：

1. APG 相比 PPO，在低层候选可行率、训练样本效率或约束违反中至少一个指标有明确且可重复优势；
2. APG 引导相对无学习版，低层扩展中位数下降至少 15%，或端到端运行时间中位数下降至少 15%；
3. 成功率下降不超过 2 个百分点；
4. SoC 或 makespan 恶化不超过 5%；
5. 独立连续碰撞验证后碰撞率为 0；
6. 关闭 Top-K 剪枝后，fallback 能恢复无学习搜索可解的实例。

“局部有效”：只在窄通道、交叉或高冲突场景有收益，且收益稳定。这仍可继续研究，但论文定位要改为 conflict-heavy scenario acceleration。

“无效”：APG 与 PPO/启发式差异不稳定，或推理开销抵消搜索收益，或成功率明显下降。此时停止多机器人扩展，先分析梯度和任务设计。

## 11. MVP 不做的内容

- 不做完整四旋翼 12D/13D 动力学；
- 不做 3D；
- 不做异构机器人；
- 不做 ROS/Gazebo；
- 不做端到端 MARL；
- 不让学习永久剪枝；
- 不同时学习高层冲突选择和低层控制；
- 不宣称严格全局最优；
- 不以动画效果替代定量实验。

## 12. MVP 通过后的下一步

1. 将 Python APG 模型导出 TorchScript/ONNX；
2. 接入 db-CBS 的 db-A* 原语展开；
3. 将高层从 CBS-lite 升级为 ECBS/EECBS 风格；
4. 加入 db-LaCAM、K-CBS、CB-MPC 的更全面对比；
5. 扩展 3D 双积分器和模型失配；
6. 再考虑论文级 GNN 冲突编码与搜索反馈联合训练。
