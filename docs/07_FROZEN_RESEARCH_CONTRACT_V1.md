# DiffGuide-CBS 冻结研究合同 v1

版本：`1.0`

冻结日期：`2026-07-22`

状态：`研究骨架冻结；工程实现、理论证明和实验结论尚未完成`

## 1. 合同目的与效力

本文件冻结 DiffGuide-CBS 第一版的研究问题、方法边界、接口语义、证据等级和投稿升级条件。它解决的是“接下来究竟实现和验证什么”，不是宣布方法已经有效。

当本文件与 `docs/01_MVP_RESEARCH_PLAN.md`、`docs/03_EXPERIMENT_PROTOCOL.md`、`docs/04_ARCHITECTURE_AND_INTERFACES.md`、`docs/05_RISK_AND_DECISION_GATES.md` 或 `docs/06_LITERATURE_TOPIC_SELECTION_AND_DRAFT.md` 中的旧研究设计冲突时：

- 方法定义、训练标签、FOCAL 接入和实验主张以本文件为准；
- 已完成代码、测试、复现证据和历史状态仍以 `PROJECT_STATUS.md` 与 `artifacts/` 为准；
- 本文件不自动修改 `TASKS.md`，后续必须把冻结合同拆成顺序任务后才能实施；
- 任何新模块必须通过本合同规定的 Gate，不得通过口头讨论直接进入完整方法。

## 2. 投稿定位

### 2.1 目标

项目按“一区主线、二区退路”组织，但不对任何分区作录用保证：

- **二区底座**：节点级残差价值学习、正确 FOCAL、价值候选带内累计冲突选择、双动力学、多机器人闭环和完整统计；
- **一区升级**：在二区底座上形成至少一项不可替代的硬贡献，优先级为严格搜索性质，其次为梯度教师的强泛化或数据效率收益，再次为高质量实体或高保真验证；
- 期刊分区和范围在投稿前按当年口径重新核对，不在本合同中永久绑定。

### 2.2 工作题目

中文工作题目：

> DiffGuide-CBS：面向动力学冲突搜索的节点级残差学习引导

英文工作题目：

> DiffGuide-CBS: Learning Node-Level Residual Guidance for Kinodynamic Conflict-Based Search

只有其他机器人动态轨迹正式进入学习模型输入，且对应消融证明模型确实利用冲突信息后，才允许在题目中加入 `Conflict-Conditioned`。当前 v1 的其他机器人轨迹只用于显式计算 `C_path`，不进入价值网络，因此不满足该命名条件。

只有 GradientTeacher 通过 R7，并相对 Value+Rank 和 Value+CostDistill 获得预注册硬收益后，才允许在题目中加入 `Gradient-Informed`。

## 3. 冻结研究问题

给定有限运动原语、动力学约束、静态障碍、有限规划时域以及 CBS 高层产生的时空硬约束，能否学习一个跨父节点可比较的节点级剩余代价残差，并仅在 FOCAL 内影响节点选择，从而在不降低成功率和解质量的条件下减少：

- 单机器人低层节点展开；
- 碰撞检查；
- CBS 低层重规划开销；
- 多机器人端到端求解时间。

第一版不再把“原语枚举顺序”或“兄弟原语局部排序”作为主研究对象。局部排序只允许作为节点价值学习的辅助监督或历史基线。

## 4. 问题与状态定义

### 4.1 双积分器状态

双积分器第一版使用：

\[
x_n=(p_{x,n},p_{y,n},v_{x,n},v_{y,n},t_n).
\]

搜索状态键量化位置和速度，并保留精确离散时间。当前没有加加速度、控制切换或原语连接连续性代价，因此上一控制和 incoming primitive 不属于 Markov 状态，不进入第一版价值网络、状态哈希或标签。

若未来引入依赖上一控制的代价或可行性，必须把上一控制正式加入状态、哈希、CLOSED、reopen、专家标签和模型输入；不得只加入网络输入。

### 4.2 固定运动原语与边代价

第一版所有原语具有相同微步数 `primitive_steps` 和动力学步长 `dt`：

\[
c_{\mathrm{edge}}=\texttt{primitive\_steps}\cdot dt.
\]

R0–R5 使用当前冻结的 5 原语库。13 原语库只作为 E8/R8 的后期密度扩展；启用时只能改变加速度离散密度，不得改变原语时长规则。变时长原语不属于 v1；一旦引入，必须重新审计状态支配、尺度归一化和次优性证明。

### 4.3 有限规划时域

v1 将代码中的时间步上限形式化为所有方法共享的有限规划时域：

\[
H_{\mathrm{plan}}>0.
\]

节点的归一化剩余时域为：

\[
b_{\mathrm{rem}}(n)=
\frac{H_{\mathrm{plan}}-(t_n-t_{\mathrm{start}})}{H_{\mathrm{plan}}}.
\]

`H_plan` 属于任务定义，可以进入模型。以下内容只是计算资源预算，禁止进入模型：

- `max_expansions`；
- 墙钟超时；
- 数据生成预算；
- 训练步数；
- 机器负载或剩余内存。

如果后续把时间步上限改回纯工程截断，则必须删除 `b_rem`，并把受截断影响的失败和标签统一改为 censored，不得仍宣称有限图上的不可行或最优。

### 4.4 约束条件

低层硬约束以当前节点时刻为基准编码：

\[
C_i^{\mathrm{rel}}(n).
\]

完整约束集合继续交给精确时空碰撞检测；定长网络输入中的截断和 padding 只影响预测，不得删除搜索器持有的约束。

## 5. Anchor OPEN 与 FOCAL

### 5.1 Anchor 值

\[
f_A(n)=g(n)+h_A(n).
\]

在启用残差非负语义和任何次优性表述前，必须证明或穷举审计 `h_A` 对冻结的目标区域、速度容差、状态量化、时域和边代价可采纳。

### 5.2 FOCAL 成员资格

\[
f_{A,\min}=\min_{n\in\mathrm{OPEN}}f_A(n),
\]

\[
\mathrm{FOCAL}=
\left\{
n\in\mathrm{OPEN}
\mid
f_A(n)\leq w f_{A,\min}
\right\},\qquad w\geq1.
\]

冻结约束：

- 学习模型不决定 FOCAL 成员资格；
- 学习模型不永久剪枝节点或原语；
- 碰撞、动力学、硬约束、duplicate 和 reopen 不依赖学习分数；
- 模型输出异常时使用确定性非学习排序回退；
- FOCAL 更新、stale node 和 OPEN 最小值必须有独立测试。

## 6. 节点级残差价值模型

### 6.1 输入

第一版冻结输入：

\[
z(n)=
\left[
x_n^{\mathrm{phys}},
x_g-x_n^{\mathrm{phys}},
b_{\mathrm{rem}}(n),
\mathrm{SDF}_{\mathrm{local}}(n),
C_i^{\mathrm{rel}}(n)
\right].
\]

其中 `x_phys` 只含动力学物理状态，不重复拼接绝对时间。禁止输入：

- incoming primitive；
- 搜索扩展数或墙钟预算；
- 专家未来真值；
- 测试集标识；
- 其他机器人轨迹 `D_-i`，除非第二阶段正式引入独立冲突预测头并重新冻结标签。

其他机器人当前轨迹在 v1 中只供显式累计冲突计算使用，不进入纯路径价值网络。

### 6.2 任务级尺度

每个任务实例只计算一次：

\[
B=\max\left(h_A(s_{\mathrm{start}}),c_{\mathrm{edge}},\varepsilon_B\right).
\]

同一任务的所有节点共用相同 `B`。该公式不包含原语数量，R0 只需在当前 5 原语下验收；后续启用 13 原语时必须重跑相关 R0 回归，且不得根据测试结果调节 `B`。

### 6.3 标签记号

- `J*(n)`：在冻结离散搜索图、硬约束、目标判定和有限时域下，已证明最优的剩余代价；
- `J_E(n)`：专家规划器找到的可行剩余代价，但未证明最优；
- `[L(n),U(n)]`：有效下界与 incumbent 可行上界；
- `censored`：预算内没有足够信息形成点值或有效区间的样本。

只有满足下列条件才能写 `J*`：

- anchor 可采纳；
- continuation search 没有超时；
- duplicate、stale 和 reopen 正确；
- OPEN 下界与终止条件正确；
- 状态量化、目标容差和有限时域已冻结。

### 6.4 残差目标与恢复

精确样本的归一化残差为：

\[
\delta^*(n)=\frac{J^*(n)-h_A(n)}{B}.
\]

模型输出原始残差：

\[
\widetilde\delta(n)=r_\theta(z(n)).
\]

仅在 anchor 可采纳性 Gate 通过后，部署时使用：

\[
\widehat\delta(n)=\max(0,\widetilde\delta(n)),
\]

\[
\widehat J(n)=h_A(n)+B\widehat\delta(n),
\]

\[
\widehat F(n)=g(n)+\widehat J(n).
\]

若 anchor 审计未通过，禁止启用非负截断和 `J*-h` 的物理解释；应先修复启发式，而不是让网络掩盖错误。

### 6.5 训练损失

精确样本：

\[
L_{\mathrm{exact}}
=\operatorname{Huber}(\widehat\delta,\delta^*).
\]

区间样本先恢复 `J_hat`，再使用：

\[
L_{\mathrm{interval}}
=\max(0,L-\widehat J)^2
+\max(0,\widehat J-U)^2.
\]

非负惩罚：

\[
L_{\mathrm{nonneg}}
=\max(0,-\widetilde\delta)^2.
\]

排序损失只使用可确定顺序的节点对：

- 两个精确点值可直接比较总值 `g+J*`；
- 区间样本仅当 `U_i < L_j` 或 `U_j < L_i` 时生成排序；
- 区间重叠和无有效上界的 censored 样本不强制排序。

将不含排序项的价值损失记为：

\[
L_{\mathrm{value}}=
\lambda_eL_{\mathrm{exact}}
+\lambda_iL_{\mathrm{interval}}
+\lambda_nL_{\mathrm{nonneg}}.
\]

第一阶段 Value+Rank 的总损失为：

\[
L_{\mathrm{L2}}
=L_{\mathrm{value}}+\lambda_rL_{\mathrm{rank}}.
\]

所有权重必须写入配置并通过 validation 冻结。超时且没有 incumbent 的样本默认不进入数值回归；任何单侧截尾损失都必须作为预注册消融单独验证。

## 7. 价值候选带与显式累计冲突

### 7.1 候选带

在当前 FOCAL 内计算：

\[
\widehat F_{\min}
=\min_{n\in\mathrm{FOCAL}}\widehat F(n),
\]

\[
\eta_F=\rho_Fc_{\mathrm{edge}},
\]

\[
\mathcal S_\eta=
\left\{
n\in\mathrm{FOCAL}
\mid
\widehat F(n)\leq\widehat F_{\min}+\eta_F
\right\}.
\]

`rho_F` 只允许在 validation 上选择，测试集冻结。`rho_F=0` 表示近似严格价值选择。

`B` 与 `eta_F` 只依赖任务、边代价和冻结超参数，不得把原语数量或原语 ID 写入二者的计算公式。

### 7.2 累计冲突定义

CBS 高层重规划机器人 `i` 时，其他机器人当前轨迹记作 `D_-i`。对新边的每个动力学微步，使用与正式验证相同的机器人半径、安全裕量和连续分段碰撞语义：

\[
\Delta C_{\mathrm{edge}}
=\sum_{\tau\in\mathrm{edge}}
\mathbf 1\left[
\exists j\neq i,
\operatorname{collision}(i,j,\tau)
\right].
\]

同一微步与多个机器人冲突时 v1 只计一次。轨迹结束后采用冻结的终点等待语义。

\[
C_{\mathrm{path}}(n)
=C_{\mathrm{path}}(\operatorname{parent}(n))
+\Delta C_{\mathrm{edge}},
\qquad C_{\mathrm{path}}(s)=0.
\]

FOCAL 内最终选择：

\[
n^*=\arg\min_{n\in\mathcal S_\eta}
\left(C_{\mathrm{path}}(n),h_A(n),\operatorname{id}(n)\right).
\]

单机器人约束阶段没有 `D_-i`，主方法退化为 Value-only；ConstraintRisk 作为独立手工基线，不冒充多机器人冲突选择。

### 7.3 重复状态不变量与冲突支配

v1 的每次扩展都增加相同的原语时长和边代价，状态键又保留精确离散时间。因此，从同一起点出发时，下式是必须成立的代码不变量，而不是经验上的“通常成立”：

\[
k(n_a)=k(n_b)
\Longrightarrow
|g(n_a)-g(n_b)|\leq\varepsilon_g.
\]

检测到相同状态键时必须先执行等价的 fail-fast 断言：

```python
if state_key_a == state_key_b:
    assert abs(g_a - g_b) <= epsilon_g
```

状态记录升级为：

\[
\operatorname{best}[k(n)]=(g(n),C_{\mathrm{path}}(n)).
\]

在上述不变量成立时，相同状态键只保留累计冲突最小的标签：

\[
C_{\mathrm{keep}}=min C_{\mathrm{path}}.
\]

要求：

- 同状态键但 `g` 超出容差时立即失败，不得静默继续或自动改变支配规则；
- 同状态、同 `g` 时保留累计冲突更小的路径；
- OPEN stale 检查、CLOSED 和 reopen 使用同一支配关系；
- 必须证明未来转移、未来硬约束和代价只依赖当前状态与未来时间，不依赖被删除路径的其他历史；
- 若主动引入变时长、非时间边代价或历史相关代价，本不变量立即失效；此时必须重新冻结合同，并使用 Pareto 支配或给出新的证明。Pareto 标签 `a` 支配 `b` 当且仅当：

\[
g_a\leq g_b,\qquad C_a\leq C_b,
\]

且至少一项严格小于。

## 8. 第一版方法与基线边界

### 8.1 完整候选方法

第一版完整候选仅包含：

1. 正确 Anchor OPEN 与 FOCAL；
2. 节点级残差价值预测；
3. 精确/区间/排序监督；
4. 价值候选带；
5. 候选带内显式累计冲突选择；
6. 确定性 fallback。

### 8.2 不属于完整方法

- M0 OnlineModelCost：搜索时在线枚举冻结的短视界候选控制序列并计算 `J_H`，属于独立强基线；其部署成本包含在线模型 rollout；
- M1 Value+CostDistill：仅用于 R7 教师对照，不属于 R5 二区主方法；
- APG、PPO：历史学习基线或诊断，不作为 v1 核心贡献；
- GradientTeacher：一区升级 Gate；
- 冲突预测头：仅在显式冲突方法不足且标签定义通过审计后考虑；
- GNN、Transformer、扩散模型、联合高低层训练：冻结禁止项。

### 8.3 M1 Value+CostDistill 合同

对离线训练节点 `n`，使用与 M0 相同且已冻结的短视界、候选控制序列、动力学、约束和代价定义，生成节点级辅助教师：

\[
y_{\mathrm{cost}}(n)
=\min_{U\in\mathcal U_H^{\mathrm{feas}}(n)}J_H(n,U).
\]

没有可行短视界候选时，该样本记为 censored 或从数值回归中排除，不得填入任意大常数冒充真值。教师目标只使用 train split 统计量归一化，并由共享编码器上的训练期辅助标量头预测：

\[
L_{\mathrm{cost}}
=\operatorname{Huber}\!\left(\widehat y_{\mathrm{cost}},\widetilde y_{\mathrm{cost}}\right),
\qquad
L_{\mathrm{M1}}
=L_{\mathrm{L2}}+\lambda_cL_{\mathrm{cost}},
\quad \lambda_c\geq 0.
\]

M1 部署时移除辅助头，只保留与 L2 相同的节点价值输出和 FOCAL 选择规则，不执行在线模型 rollout。M0 与 M1 必须分别报告在线搜索开销、离线教师生成成本、训练开销和部署推理开销；不得把 M0 称为蒸馏方法。

## 9. 理论主张边界

完成实现与证明前只允许声称：

- 学习分数只影响 FOCAL 内选择，不改变 FOCAL 成员资格；
- 学习模型不直接判定安全、可行或无解；
- 禁用学习后可回退到冻结的非学习 FOCAL；
- 在给定固定原语搜索图上，所有被搜索器接受的动作仍由基础合法性检查决定。

禁止提前声称：

- 完整系统继承 EECBS 或 db-ECBS 的全部有界次优性质；
- 连续空间完备性；
- 概率完备性或渐近最优性；
- 学习模型保持最优性；
- 对所有动力学或所有地图泛化。

一区理论路线至少需要证明：

1. anchor 可采纳；
2. FOCAL 维护正确；
3. stale、duplicate、reopen 正确；
4. `(g,C_path)` 支配安全；
5. 学习和候选带只改变允许范围内的选择；
6. 低层界与 CBS 高层界如何组合；
7. 小规模穷举结果与定理一致。

## 10. 贡献—证据合同

| 编号 | 候选贡献 | 最低证据 | 当前状态 |
|---|---|---|---|
| C1 | 跨父节点可比较的节点残差价值 | 校准误差、排序一致性、Value-only 消融 | 待实现 |
| C2 | 学习价值减少低层搜索工作量 | 强同框架基线、固定测试集、置信区间 | 待实现 |
| C3 | 价值候选带与累计冲突互补 | Value-only、Conflict-only、组合三方比较 | 待实现 |
| C4 | 安全和解质量不劣 | 独立连续碰撞验证、成功率、SOC、makespan | 部分基础设施已完成，CBS 待实现 |
| C5 | 跨地图、规模和动力学泛化 | 双动力学、未见地图、未见冲突拓扑 | 待实现 |
| C6 | 严格搜索性质或梯度教师硬贡献 | 定理与穷举，或预注册梯度 Gate | 条件升级 |

没有证据的贡献只能写成研究假设或待验证内容，不得进入结果型摘要。

## 11. 冻结项与变更程序

### 11.1 冻结项

- 节点级残差预测代替跨父节点原语分数；
- FOCAL 成员资格与学习解耦；
- 价值候选带内使用显式 `C_path`；
- v1 不输入 incoming primitive 和其他机器人轨迹；
- `B`、`eta_F`、标签等级和 duplicate 支配规则；
- M0 OnlineModelCost 独立；M1 Value+CostDistill 与 GradientTeacher 仅走 R7 Gate，不阻塞 R5；
- 不使用永久 top-k 裁剪。

### 11.2 允许在 validation 冻结的参数

- `w`；
- `rho_F`；
- 网络宽度与深度；
- SDF patch 尺寸；
- 最大约束数及排序规则；
- 损失权重；
- 标签采样数量和分层比例。

### 11.3 结构变更条件

只有出现以下证据之一才能重新打开结构讨论：

- Value-only 无法学习跨节点可比较值；
- 显式冲突选择与价值选择产生系统性负迁移；
- `(g,C_path)` 支配被反例推翻；
- 第二动力学无法使用同一状态/标签合同；
- 外部最新工作与本方法直接同构并消除新颖性。

任何结构变更必须形成新的版本号、反例、替代方案和回归实验，不得直接覆盖本文件。

## 12. 主要原始依据与查新边界

本合同参考以下原始论文或官方页面；它们用于界定竞争强度，不构成本项目已复现证据：

- [db-ECBS：交互感知动力学多机器人规划](https://ojs.aaai.org/index.php/AAAI/article/view/41400)
- [db-LaCAM：面向最多 50 个机器人的轻量动力学多机器人搜索](https://openreview.net/forum?id=bXSZH2UdyB)
- [K-ARC：面向最多 32 个平面机器人的自适应协调](https://arxiv.org/abs/2501.01559)
- [Learning Heuristic Search via Imitation](https://proceedings.mlr.press/v78/bhardwaj17a.html)
- [Learning to Resolve Conflicts for MAPF with CBS](https://ojs.aaai.org/index.php/AAAI/article/view/17341)
- [PODS：利用可微仿真产生动作价值梯度](https://proceedings.mlr.press/v139/mora21a.html)
- [Do Differentiable Simulators Give Better Policy Gradients?](https://proceedings.mlr.press/v162/suh22b.html)

截至冻结日，db-LaCAM、K-ARC 以及 2026 年出现的并行/渐近最优 ARC 变体表明竞争基线仍在快速提高。正式投稿前必须重新检索最近 12 个月论文，并核对题名、摘要、方法与公开代码；“本次核心文献池未发现同构方法”不得改写成无边界的首创声明。
## 执行顺序补充：Idea-first 解锁

冻结方法合同不等于立即实现全部论文工程。R0 后必须先通过低层 Idea MVP 和多机器人 Idea MVP；仅在 MVP Gate 通过后才可启动论文规模实验。本文的方法定义、接口语义和最终论文标准不因 MVP 缩小而降低，MVP 只承担低成本继续/停止决策。
