# DiffGuide-CBS 文献审查、选题决策与论文初稿

> 状态：`HISTORICAL_TOPIC_DRAFT`
>
> 本文件记录 2026-07-21 的文献检索和旧方案选择过程。当前方法、任务顺序和状态以 `docs/07`–`docs/11` 为准；本文件中关于 APG/PPO、原语排序或当前下一项任务的描述不得覆盖当前冻结合同。

检索日期：2026-07-21  
文献范围：截至检索日可核验的论文原始页面或作者稿；共 60 篇。  
摘要说明：下列“摘要要点”均为对论文摘要的中文转述，不是原文复制；2025—2026 年条目中包含尚未正式同行评审的预印本，不能与已发表论文等同对待。

## 1. 直接结论

唯一建议选题：**DiffGuide-CBS：面向动力学约束多机器人规划的冲突条件解析搜索引导**。

建议英文工作标题：*DiffGuide-CBS: Conflict-Conditioned Analytic Search Guidance for Kinodynamic Multi-Robot Planning*。

核心方法不是让神经策略替代搜索，而是训练一个同时吸收“可微动力学梯度”和“搜索专家排序”的运动原语评分器，在 CBS 低层重规划中仅改变候选原语的展开顺序，不永久裁剪任何原语。该设计与现有项目的二维双积分器、固定运动原语、Motion-Primitive A*、冲突条件观测、APG/PPO 训练框架最接近，新增工程集中在数据合同修复、离散原语排序损失和 CBS 接入三个位置。

当前不能写成已证实结论。现有数据存在有效样本坍缩，PPO 的 GAE 跨环境递推，APG 与 PPO 的动作语义不一致，且当前证据链不能支撑算法有效性。论文推进必须先关闭这些问题。

## 2. 为什么不继续写成“APG 对比 PPO”

| 候选方向 | 现有代码复用 35% | 创新空间 25% | 低成本取证 25% | 高水平期刊潜力 15% | 加权分 |
|---|---:|---:|---:|---:|---:|
| A. APG 与 PPO 的直接控制器比较 | 5.0 | 2.0 | 4.5 | 2.0 | 3.68 |
| B. 单机器人学习式运动原语排序 | 4.8 | 3.0 | 4.5 | 3.0 | 4.01 |
| **C. 冲突条件的解析—模仿混合搜索引导** | **4.5** | **4.4** | **4.0** | **4.2** | **4.31** |
| D. 带严格次优界的学习式 FOCAL 排序 | 3.8 | 4.5 | 2.5 | 4.6 | 3.77 |

方向 A 的主要问题是：APG 的优势已被多篇可微仿真控制论文讨论；仅换到二维双积分器难形成足够的新问题；现有软动作混合与 PPO 离散采样也构成不公平比较。方向 D 理论价值高，但需要先严格实现 OPEN/FOCAL、不变式和界证明，不符合“最小时间成本”。方向 C 位于 CBS、学习式启发、可微仿真三个文献群的交叉处，且可以把“保持搜索空间”写成明确的边界，而不夸大完整性或次优界。

## 3. 60 篇高相关论文及摘要要点

后文引用标识 `[L1]`—`[L60]` 与本节编号一一对应。

### 3.1 动力学约束、多机器人与 CBS

1. **Conflict-based Search for Multi-Robot Motion Planning with Kinodynamic Constraints**（2022，K-CBS）  
   来源：[arXiv:2207.00576](https://arxiv.org/abs/2207.00576)  
   摘要要点：把 CBS 从离散 MAPF 推广到连续动力学约束的多机器人运动规划；低层可接入采样式动力学规划器，并继承其概率完备性。它是本项目“CBS 外层加动力学低层”的最直接先例。

2. **db-CBS: Discontinuity-Bounded Conflict-Based Search for Multi-Robot Kinodynamic Motion Planning**（2023）  
   来源：[arXiv:2309.16445](https://arxiv.org/abs/2309.16445)  
   摘要要点：组合 CBS、db-A* 与联合轨迹优化，通过逐步缩小运动原语连接处的不连续界获得多机器人动力学可行轨迹，强调异构动力学、形状与执行约束。

3. **db-LaCAM: Fast and Scalable Multi-Robot Kinodynamic Motion Planning with Discontinuity-Bounded Search and Lightweight MAPF**（2025，预印本）  
   来源：[arXiv:2512.06796](https://arxiv.org/abs/2512.06796)  
   摘要要点：用轻量 MAPF 协调和预计算动力学运动原语提升可扩展性，报告在二维、三维和不同动力学下扩展到数十机器人，并给出实体实验。

4. **Conflict-Based Model Predictive Control for Scalable Multi-Robot Motion Planning**（2023/2024）  
   来源：[arXiv:2303.01619](https://arxiv.org/abs/2303.01619)  
   摘要要点：高层沿用 CBS 的冲突树，低层使用 MPC 处理连续空间、动力学和执行器约束；结果说明仅跟踪离散高层路径会在狭窄交互中产生意外碰撞。

5. **pc-dbCBS: Kinodynamic Motion Planning of Physically-Coupled Robot Teams**（2025，预印本）  
   来源：[arXiv:2505.10355](https://arxiv.org/abs/2505.10355)  
   摘要要点：把 db-CBS 扩展到刚性或柔性耦合的机器人团队，以三级冲突检测和交替状态表示保持概率完备性与渐近最优性质。

6. **Representation-Optimal Multi-Robot Motion Planning Using Conflict-Based Search**（2021）  
   来源：[作者项目页及 DOI](https://parasollab.web.illinois.edu/papers/Solis-rmmpuc-2021/)  
   摘要要点：在各机器人独立连续状态空间的路网表示上应用 CBS，兼顾耦合方法的质量与解耦方法的可扩展性，并处理异构团队和高自由度机械臂。

7. **Multi-agent Pathfinding with Continuous Time**（2022）  
   来源：[期刊原始页面](https://www.sciencedirect.com/science/article/pii/S0004370222000029)  
   摘要要点：提出 CCBS 和 SMT-CCBS，允许连续时间、非单位动作时长和有几何形状的智能体，以 SIPP 处理低层安全时间区间。

8. **Improving Continuous-time Conflict Based Search**（2021）  
   来源：[AAAI 原始页面](https://ojs.aaai.org/index.php/AAAI/article/view/17338)  
   摘要要点：把冲突优先级、不相交分裂和高层启发式移植到 CCBS；实验显示这些机制显著改善连续时间 CBS 的可扩展性。

9. **Clique Analysis and Bypassing in Continuous-Time Conflict-Based Search**（2023）  
   来源：[arXiv:2312.16106](https://arxiv.org/abs/2312.16106)  
   摘要要点：针对连续时间 CBS 的代价与空间对称性，引入 bypassing、二分团约束及其与不相交分裂的组合，减少重复冲突分支。

10. **EECBS: A Bounded-Suboptimal Search for Multi-Agent Path Finding**（2020/2021）  
    来源：[arXiv:2010.01367](https://arxiv.org/abs/2010.01367)  
    摘要要点：在 CBS 中结合显式估计搜索和 FOCAL 机制，以可控解质量损失换取更低求解时间，是本项目若后续主张 bounded-suboptimal 时必须严格对齐的基线。

11. **Learning to Resolve Conflicts for Multi-Agent Path Finding with Conflict-Based Search**（2020）  
    来源：[arXiv:2012.06005](https://arxiv.org/abs/2012.06005)  
    摘要要点：构造能减少 CBS 冲突树规模的冲突选择 oracle，再训练模型模仿 oracle；直接证明“学习可以优化 CBS 排序决策”，但学习位置在高层冲突选择。

12. **Resolving Head-On Conflicts for Multi-Agent Path Finding with Conflict-Based Search**（2020）  
    来源：[arXiv:2007.03575](https://arxiv.org/abs/2007.03575)  
    摘要要点：识别会在子节点中再次出现的迎头冲突，并在一次分裂中联合处理潜在冲突，可作为本项目冲突类型编码和困难样例构造依据。

13. **Multi-agent Path Finding in Continuous Environment**（2024，CE-CBS）  
    来源：[arXiv:2409.10680](https://arxiv.org/abs/2409.10680)  
    摘要要点：在连续环境中以 CBS 负责高层冲突处理、RRT* 负责低层规划，使智能体沿平滑曲线运动而非局限于离散网格。

14. **CL-MAPF: Multi-Agent Path Finding for Car-Like Robots with Kinematic and Spatiotemporal Constraints**（2020）  
    来源：[arXiv:2011.00441](https://arxiv.org/abs/2011.00441)  
    摘要要点：面向非完整约束的车式机器人形式化 MAPF，强调传统点机器人、全向运动和同步动作假设对真实系统的限制。

15. **Adaptive-Horizon Conflict-Based Search for Closed-Loop Multi-Agent Path Finding**（2026，预印本）  
    来源：[arXiv:2602.12024](https://arxiv.org/abs/2602.12024)  
    摘要要点：在闭环 MAPF 中自适应规划视界，使机器人不必等待完整远期方案后再执行，针对延迟和实时重规划之间的矛盾。

16. **Multi-Agent Path Finding Among Dynamic Uncontrollable Agents with Statistical Safety Guarantees**（2025，预印本）  
    来源：[arXiv:2507.22282](https://arxiv.org/abs/2507.22282)  
    摘要要点：在 ECBS 中加入对不可控动态体的学习预测和保形校准，为不确定交通提供统计安全约束，说明学习模块可以嵌入搜索同时保留清晰的安全边界。

17. **Online Guidance Graph Optimization for Lifelong Multi-Agent Path Finding**（2024）  
    来源：[arXiv:2411.16506](https://arxiv.org/abs/2411.16506)  
    摘要要点：根据实时交通在线优化引导策略，为 lifelong MAPF 的 PIBT 类求解器提供方向偏置；支持“引导而非替代求解器”的研究范式。

18. **LNS2+RL: Combining Multi-Agent Reinforcement Learning with Large Neighborhood Search in Multi-Agent Path Finding**（2024）  
    来源：[arXiv:2405.17794](https://arxiv.org/abs/2405.17794)  
    摘要要点：把多智能体强化学习用于 LNS2 的局部修复环节，以学习策略改善传统优先级规划器的修复质量，属于搜索—学习混合路线。

19. **Subdimensional Expansion Using Attention-Based Learning for Multi-Agent Path Finding**（2021）  
    来源：[arXiv:2109.14695](https://arxiv.org/abs/2109.14695)  
    摘要要点：学习注意力机制预测应耦合的智能体子集，帮助 M* 类子维扩展减少联合状态空间增长，表明冲突相关条件信息具有明确搜索价值。

20. **MAPFAST: A Deep Algorithm Selector for Multi Agent Path Finding using Shortest Path Embeddings**（2021）  
    来源：[arXiv:2102.12461](https://arxiv.org/abs/2102.12461)  
    摘要要点：用最短路嵌入预测不同 MAPF 实例适合的求解器，依据是不存在对所有地图都占优的单一算法；提示本项目必须按冲突密度和地图族分层报告结果。

### 3.2 动力学搜索与运动原语

21. **db-A*: Discontinuity-bounded Search for Kinodynamic Mobile Robot Motion Planning**（2022）  
    来源：[arXiv:2203.11108](https://arxiv.org/abs/2203.11108)  
    摘要要点：用可复用的短轨迹作为图边，允许顶点处存在用户给定的小不连续，再交由轨迹优化修复；为 db-CBS 的低层搜索提供基础。

22. **iDb-RRT: Sampling-based Kinodynamic Motion Planning with Motion Primitives and Trajectory Optimization**（2024）  
    来源：[arXiv:2403.10745](https://arxiv.org/abs/2403.10745)  
    摘要要点：把不连续有界搜索、运动原语与轨迹优化结合到采样式规划中，目标是比随机控制传播更快地产生动力学可行解。

23. **Accelerating db-A* for Kinodynamic Motion Planning Using Diffusion**（2025，预印本）  
    来源：[arXiv:2503.05539](https://arxiv.org/abs/2503.05539)  
    摘要要点：训练扩散模型按具体问题生成运动原语，以提升 db-A* 的首解速度和解质量；它是“生成原语”路线，而本项目更适合“保持固定原语并学习排序”。

24. **A Generalized Label Correcting Method for Optimal Kinodynamic Motion Planning**（2016）  
    来源：[arXiv:1607.06966](https://arxiv.org/abs/1607.06966)  
    摘要要点：提出分辨率完备的最优动力学规划方法，不依赖局部连接器，并给出标签修正条件，是分析有限原语分辨率边界的重要理论参照。

25. **Design of Admissible Heuristics for Kinodynamic Motion Planning via Sum-of-Squares Programming**（2016）  
    来源：[arXiv:1609.06277](https://arxiv.org/abs/1609.06277)  
    摘要要点：给出动力学规划启发式可采纳的充分条件，并用平方和规划优化启发式；说明若学习分数进入主启发式，理论审查会非常严格。

26. **The Virtues of Laziness: Multi-Query Kinodynamic Motion Planning with Lazy Methods**（2024）  
    来源：[arXiv:2403.07867](https://arxiv.org/abs/2403.07867)  
    摘要要点：LazyBoE 联合离散状态与控制空间，把昂贵检查延后，并在多次查询中摊销规划成本；可作为低成本搜索加速的非学习基线。

27. **RL-RRT: Kinodynamic Motion Planning via Learning Reachability Estimators from RL Policies**（2019）  
    来源：[arXiv:1907.04799](https://arxiv.org/abs/1907.04799)  
    摘要要点：利用强化学习策略学习局部可达性估计，辅助 RRT 选择候选状态并解决困难 steering，代表学习与经典动力学规划器的混合方法。

28. **Online Time-Informed Kinodynamic Motion Planning of Nonlinear Systems**（2024）  
    来源：[arXiv:2407.02933](https://arxiv.org/abs/2407.02933)  
    摘要要点：通过时间可达集合限制采样式动力学规划的搜索域，加快向时间最优解收敛；其加速依赖域限制，与本项目不裁剪原语的边界不同。

29. **A Modular Framework for Motion Planning using Safe-by-Design Motion Primitives**（2019）  
    来源：[arXiv:1905.00495](https://arxiv.org/abs/1905.00495)  
    摘要要点：以有限低层运动原语、机动自动机和高层策略构造多机器人规划框架，突出原语转移约束和安全设计。

30. **Hierarchically Consistent Motion Primitives for Quadrotor Coordination**（2019）  
    来源：[arXiv:1905.00500](https://arxiv.org/abs/1905.00500)  
    摘要要点：从低层网格运动原语构造层次一致的高层原语，用于大规模多智能体协调；显示原语库结构本身会影响规划可扩展性。

31. **Dispersion-Minimizing Motion Primitives for Search-Based Motion Planning**（2021）  
    来源：[arXiv:2103.14603](https://arxiv.org/abs/2103.14603)  
    摘要要点：从覆盖分散度角度优化搜索式规划图和运动原语集合，以改善动态可行性、质量和实时性，可作为固定原语库设计依据。

32. **MeshA*: Efficient Path Planning With Motion Primitives**（2024）  
    来源：[arXiv:2412.10320](https://arxiv.org/abs/2412.10320)  
    摘要要点：针对网格对齐的有限运动原语构造更高效的 A* 表示，关注原语扫掠单元和由此诱导的搜索图。

33. **Computing a Minimal Set of t-Spanning Motion Primitives for Lattice Planners**（2019）  
    来源：[arXiv:1903.10483](https://arxiv.org/abs/1903.10483)  
    摘要要点：研究满足给定路径代价膨胀界的最小原语集合，揭示原语数量、连通性和近似质量的权衡。

34. **Policy Optimization to Learn Adaptive Motion Primitives in Path Planning with Dynamic Obstacles**（2022）  
    来源：[arXiv:2212.14307](https://arxiv.org/abs/2212.14307)  
    摘要要点：以策略优化学习动态环境下的自适应运动原语，面向非完整机器人协调全局与局部规划。

35. **MPC-MPNet: Model-Predictive Motion Planning Networks for Fast, Near-Optimal Planning under Kinodynamic Constraints**（2021）  
    来源：[arXiv:2101.06798](https://arxiv.org/abs/2101.06798)  
    摘要要点：以模仿学习、神经生成器和模型预测结构处理动力学约束，并通过与经典规划器结合恢复最坏情形保证。

### 3.3 学习引导的搜索与规划

36. **Learning Heuristic Search via Imitation**（2017，SaIL）  
    来源：[PMLR 原始页面](https://proceedings.mlr.press/v78/bhardwaj17a.html)  
    摘要要点：训练启发式策略模仿具有全局信息的动态规划 oracle，直接以减少搜索展开为学习目标，并给出模仿学习性能分析。

37. **Path Planning using Neural A* Search**（2021）  
    来源：[PMLR 原始页面](https://proceedings.mlr.press/v139/yonetani21a.html)  
    摘要要点：把 A* 重写为可微模块，由编码器生成引导图，并以专家路径监督端到端训练；核心指标是路径质量与搜索展开之间的权衡。

38. **Value Iteration Networks**（2016）  
    来源：[arXiv:1602.02867](https://arxiv.org/abs/1602.02867)  
    摘要要点：把近似值迭代表示为可微卷积规划模块，使网络能够学习含规划推理的策略，并提升跨地图泛化。

39. **Gated Path Planning Networks**（2018）  
    来源：[arXiv:1806.06408](https://arxiv.org/abs/1806.06408)  
    摘要要点：将 VIN 重新解释为循环卷积网络并加入门控更新，缓解深层规划模块的训练不稳定和随机种子敏感问题。

40. **Motion Planning Networks**（2018）  
    来源：[arXiv:1806.05767](https://arxiv.org/abs/1806.05767)  
    摘要要点：MPNet 从点云、起点和目标直接生成路径，追求高维规划的快速推理；其纯学习输出需要碰撞检查与修复才能稳健使用。

41. **Motion Planning Networks: Bridging the Gap Between Learning-based and Classical Motion Planners**（2019）  
    来源：[arXiv:1907.06013](https://arxiv.org/abs/1907.06013)  
    摘要要点：把 MPNet 视为学习的近优启发，与经典采样式规划器结合，从而在快速生成之外提供最坏情形理论保证。

42. **Motion Planning Transformers: A Motion Planning Framework for Mobile Robots**（2021）  
    来源：[arXiv:2106.02791](https://arxiv.org/abs/2106.02791)  
    摘要要点：用 Transformer 预测包含可行路径的区域，限制采样式规划搜索域，并处理可变地图尺寸和非完整机器人。

43. **Learning Sampling Distributions for Robot Motion Planning**（2017）  
    来源：[arXiv:1709.05448](https://arxiv.org/abs/1709.05448)  
    摘要要点：学习非均匀采样分布，把样本集中到受动力学或碰撞约束限制的有效区域，以加速采样式规划。

44. **Dynamically Constrained Motion Planning Networks for Non-Holonomic Robots**（2020）  
    来源：[arXiv:2008.05112](https://arxiv.org/abs/2008.05112)  
    摘要要点：Dynamic MPNet 针对非完整机器人修改训练与规划网络，兼顾实时推理、数据效率和泛化能力。

45. **Constrained Motion Planning Networks X**（2020）  
    来源：[arXiv:2010.08707](https://arxiv.org/abs/2010.08707)  
    摘要要点：CoMPNetX 用条件生成模型引导约束流形上的采样式规划，以减少投影失败和迭代修正成本。

### 3.4 可微仿真与解析策略梯度

46. **Training Efficient Controllers via Analytic Policy Gradient**（2022）  
    来源：[arXiv:2209.13052](https://arxiv.org/abs/2209.13052)  
    摘要要点：通过可微仿真直接反传跟踪误差训练控制器，并用课程学习缓解 APG 不稳定；在飞行器控制中比较 MPC 和模型自由强化学习。

47. **Do Differentiable Simulators Give Better Policy Gradients?**（2022）  
    来源：[arXiv:2202.00817](https://arxiv.org/abs/2202.00817)  
    摘要要点：从偏差和方差分析一阶与零阶梯度，指出刚性、非光滑和长时域会损害解析梯度，并提出混合阶数估计。

48. **Accelerated Policy Learning with Parallel Differentiable Simulation**（2022，SHAC）  
    来源：[arXiv:2204.07137](https://arxiv.org/abs/2204.07137)  
    摘要要点：以短时域解析梯度和光滑 critic 缓解长时反传的局部极值及梯度爆炸/消失，在并行可微仿真中提高样本与墙钟效率。

49. **Adaptive Horizon Actor-Critic for Policy Learning in Contact-Rich Differentiable Simulation**（2024，AHAC）  
    来源：[arXiv:2405.17784](https://arxiv.org/abs/2405.17784)  
    摘要要点：分析接触引起的一阶模型式强化学习采样误差，并自适应选择反传视界，降低刚性动力学对梯度质量的破坏。

50. **Learning Quadrotor Control From Visual Features Using Differentiable Simulation**（2024）  
    来源：[arXiv:2410.15979](https://arxiv.org/abs/2410.15979)  
    摘要要点：把视觉特征与可微动力学连接，通过低方差解析梯度训练四旋翼控制，探索从状态控制走向感知控制的实机应用。

51. **Learning Deployable Locomotion Control via Differentiable Simulation**（2024）  
    来源：[arXiv:2404.02887](https://arxiv.org/abs/2404.02887)  
    摘要要点：设计兼顾物理保真和可用梯度的接触模型，减少软接触造成的仿真偏差，强调可微仿真的梯度正确性与部署性必须同时验证。

52. **Autonomous Vehicle Controllers From End-to-End Differentiable Simulation**（2024）  
    来源：[arXiv:2409.07965](https://arxiv.org/abs/2409.07965)  
    摘要要点：在大规模自动驾驶数据和可微仿真中使用 APG 训练控制器，目标是改善行为克隆在新场景中的泛化和模型自由强化学习的样本效率。

53. **Efficient Differentiable Simulation of Articulated Bodies**（2021）  
    来源：[arXiv:2109.07719](https://arxiv.org/abs/2109.07719)  
    摘要要点：用空间代数与伴随法高效计算刚体前向动力学梯度，减少自动微分的时间和内存开销，展示系统辨识和控制优化用途。

54. **Learning Quadruped Locomotion Using Differentiable Simulation**（2024）  
    来源：[arXiv:2403.14864](https://arxiv.org/abs/2403.14864)  
    摘要要点：以高保真正向仿真和简化梯度替代模型组合处理非连续动力学，说明用于反传的模型不必与正向环境完全相同，但必须验证梯度有用性。

55. **Leveraging Reward Gradients For Reinforcement Learning in Differentiable Physics Simulations**（2022）  
    来源：[arXiv:2203.02857](https://arxiv.org/abs/2203.02857)  
    摘要要点：提出交叉熵解析策略梯度，将可微奖励梯度与更稳健的搜索分布结合，针对纯解析梯度容易被局部结构误导的问题。

### 3.5 评估、选择与鲁棒性

56. **Accelerating Focal Search in Multi-Agent Path Finding with Tighter Lower Bounds**（2025，预印本）  
    来源：[arXiv:2503.03779](https://arxiv.org/abs/2503.03779)  
    摘要要点：针对 ECBS/EECBS 的 FOCAL 搜索构造更紧下界，说明 FOCAL 性能不仅由二级排序决定，也受下界质量支配。

57. **No Panacea in Planning: Algorithm Selection for Suboptimal Multi-Agent Path Finding**（2024）  
    来源：[arXiv:2404.03554](https://arxiv.org/abs/2404.03554)  
    摘要要点：研究次优 MAPF 求解器的实例级选择，强调不同场景、时间限制与质量要求下不存在统一占优算法。

58. **QD-MAPPER: A Quality Diversity Framework to Automatically Evaluate Multi-Agent Path Finding Algorithms in Diverse Maps**（2024）  
    来源：[arXiv:2409.06888](https://arxiv.org/abs/2409.06888)  
    摘要要点：用质量多样性算法和神经元胞自动机生成多样地图，主动发现 MAPF 算法薄弱区域，适合补强固定人工地图造成的评估偏差。

59. **Learning Selective Communication for Multi-Agent Path Finding**（2021）  
    来源：[arXiv:2109.05413](https://arxiv.org/abs/2109.05413)  
    摘要要点：学习在去中心化 MAPF 中选择通信对象，减少广播冗余并改善拥堵协作；可作为“冲突邻居信息应如何编码”的旁证。

60. **Tracking Progress in Multi-Agent Path Finding**（2023）  
    来源：[arXiv:2305.08446](https://arxiv.org/abs/2305.08446)  
    摘要要点：讨论 MAPF 进展难以统一衡量的问题，指出求解器、实例集与计算预算差异会导致不可比结论，支持本项目采用冻结任务清单和同机协议。

## 4. 文献交叉后得到的研究缺口

检索到的工作分别覆盖了以下三件事，但没有在同一框架内同时完成：

1. K-CBS、db-CBS、db-LaCAM 和 CB-MPC 将 CBS 推向连续空间和动力学约束，但没有把可微动力学产生的解析梯度用于冲突条件下的离散运动原语排序。
2. 学习式 CBS 工作主要优化高层冲突选择；SaIL、Neural A*、MPNet 等优化搜索启发、引导图或采样分布，但通常不利用已知动力学的精确梯度，也不专门处理 CBS 低层的时空冲突约束。
3. APG、SHAC 和 AHAC 证明可微仿真能提高控制学习效率，同时也揭示长时域、非光滑和松弛偏差的风险；这些方法主要输出连续控制，而不是为具有完备搜索边界的离散规划器提供排序先验。

据此形成的可检验缺口是：**解析动力学梯度能否作为冲突条件的归纳偏置，与搜索专家监督互补，在不删除运动原语的前提下减少动力学低层重规划的展开量和求解时间？**

这里的“没有同时完成”只表示本次 60 篇核心文献池未发现直接同构方法，不是法律意义或绝对意义的新颖性结论。投稿前仍需进行一次针对题名、摘要、权利要求和最新会议论文的查新。

## 5. 方法设计：最小可发表闭环

### 5.1 问题定义

给定具有位置、速度和控制界的机器人、有限运动原语集合、静态障碍以及 CBS 高层施加的时空冲突约束，低层需要找到从当前状态到目标的动力学可行、无碰撞原语序列。基础规划器仍是完整枚举给定原语分辨率下状态空间的 Motion-Primitive A*。

### 5.2 学习模块

输入只包含部署时可见的信息：当前状态、目标相对状态、局部障碍描述、当前 CBS 约束/冲突的相对时空特征和原语标识。输出为全部离散运动原语的分数。

训练信号由两部分构成：

- **搜索专家监督**：由无学习 A* 或反向代价图生成原语排序、到达代价差或 pairwise preference；直接对齐“减少搜索工作量”。
- **解析梯度正则**：在可微双积分器中对短视界冲突惩罚、目标进展和控制代价反传，约束评分变化方向；它只提供局部几何/动力学归纳偏置，不单独决定最终离散动作。

建议损失为 `L = L_rank + λ_g L_gradient_alignment + λ_c L_calibration`。第一版只用 MLP，不上 GNN、Transformer 或扩散模型。

### 5.3 搜索接入

首选接入方式：保持 A* 的主键 `f=g+h_admissible` 不变，学习分数只作为同一主键内的稳定二级排序；所有可行动作最终都进入 OPEN，不做 top-k 永久裁剪。这样可主张“搜索空间不变，最坏退化为完整搜索”，但不能在没有严格 OPEN/FOCAL 实现和证明时宣称继承 EECBS 的全局次优界。

若二级排序对连续代价下的并列节点影响太小，第二阶段再进入 FOCAL 作为二级键；这属于后续增强，不应与首版同时开发。

## 6. 工程前置修复与验收门

### Gate 0：合同和数据修复

- 数据集按地图、起终点、冲突拓扑和随机种子分组切分；去掉仅改变无效字段产生的伪样本。
- 训练、验证、测试的“有效状态哈希”交集为零；每个地图族至少包含足够多的独立几何实例，而不是少量模板重复。
- PPO 的 GAE 按 `[time, environment]` 维度计算，不允许扁平数组跨环境递推；加入可手算单元测试。
- APG、PPO 和专家都面对相同的离散运动原语集合、观测、动力学、任务分布和网络规模；软松弛只用于训练，并单独报告松弛—离散差距。
- 每个检查点记录真实 Git 提交、配置哈希和数据清单哈希。

验收标准：有效样本去重报告、零交叉分割报告、GAE 手算测试、动作语义对照表和检查点来源审计全部通过。

### Gate 1：单机器人冲突约束低层

- 基线：无学习 A*、几何启发式、随机二级排序、SaIL 式纯模仿排序、APG-only、PPO、混合方法。
- 指标：成功率、路径代价、节点展开、碰撞检查数、墙钟时间、首次可行解时间。
- 主张门槛：成功率和代价不劣于基础 A*；混合方法在预先冻结的主测试集上显著减少展开量，并在同机同线程下改善端到端时间。

### Gate 2：CBS 多机器人闭环

- 机器人数量至少覆盖 2、4、8、16；若计算允许扩展到 32。
- 场景至少包含开放区、窄通道、交叉口、仓库通道和随机障碍；按低、中、高冲突密度分层。
- 指标增加 CBS 高层节点、低层重规划次数、SOC、makespan、超时率和冲突数。
- 至少采用双积分器与一种不同结构的动力学模型；建议第二模型为 unicycle，以排除方法只适配线性双积分器的质疑。

### Gate 3：统计与消融

- 每个主设置至少 5 个训练种子；固定公开测试实例清单。
- 报告均值、中位数、95% bootstrap 置信区间和成功实例数。
- 消融：去掉解析梯度、去掉专家监督、去掉冲突条件、允许 top-k 裁剪、不同短视界、不同数据规模。
- 失败分析必须保留死锁、窄通道和高冲突失败样例。

## 7. 最小时间路线

1. **只修合同，不改模型**：关闭数据坍缩、GAE 和动作公平性问题。
2. **先做纯模仿排序器**：用现有 A* 自动生成标签，确认排序确实能减少展开。
3. **再加入解析梯度正则**：只增加一个损失项，用消融判断它是否提供额外收益。
4. **最后接 CBS**：低层接口稳定后再扩到多机器人，避免同时调训练和高层冲突树。
5. **达到 Gate 2 再写结果型摘要**：在此之前只保留带占位符的研究型摘要。

不建议近期投入：三维系统、复杂 GNN/Transformer、扩散原语生成、实机平台、可学习高层与低层联合训练。它们会扩大变量数量，却不优先解决当前最致命的证据问题。

## 8. 投稿定位

- 首选按 **IEEE Robotics and Automation Letters** 的短篇、方法明确、实验闭环规格组织；其篇幅压力要求把贡献收敛为“一个评分器、一个安全接入规则、一个系统性评估”。
- 若实验规模和理论深度不足以适应短篇高密度叙事，可转 **Robotics and Autonomous Systems**，用更长篇幅呈现数据合同、消融和失败分析。
- **IEEE Transactions on Robotics / IJRR** 只在获得严格理论、多个动力学模型、大规模多机器人实验及最好有实体验证后再考虑。

期刊分区会随年份和所采用的 JCR/中科院口径变化，不能在当前阶段承诺“一区”或“二区”；投稿前必须按当年口径复核。

## 9. 论文摘要草稿（结果未产生版）

动力学约束多机器人规划需要同时处理连续运动可行性、机器人间时空冲突与组合搜索开销。冲突搜索及其连续扩展能够通过解耦规划提高可扩展性，但其低层规划器在密集冲突场景中仍会重复展开大量动力学不可取或冲突风险较高的运动原语。学习式规划器可以提供数据驱动的搜索偏置，而可微动力学能够给出低方差的解析梯度；然而，前者往往缺少动力学归纳偏置，后者通常用于连续控制，且将学习策略直接用于动作裁剪可能破坏基础搜索的覆盖范围。本文提出 DiffGuide-CBS，一种面向动力学约束多机器人规划的冲突条件解析搜索引导方法。该方法以固定离散运动原语为动作空间，利用无学习搜索专家提供全局排序监督，并利用可微动力学产生的短视界解析梯度约束局部评分方向。推理时，学习分数仅用于 Motion-Primitive A* 的候选二级排序，不永久删除任何可行原语，因此保持给定原语分辨率下的搜索空间。我们将在双积分器和 unicycle 动力学、不同地图结构与冲突密度上，将所提方法与无学习启发式、纯模仿排序、APG、PPO 及连续时间/动力学 CBS 基线进行同预算比较。主要结果将检验该方法能否在不降低成功率和解质量的前提下减少低层节点展开、CBS 重规划和端到端求解时间，并通过解析梯度、专家监督与冲突条件消融确定各组成部分的独立作用。定量结果、置信区间和适用边界将在完成冻结测试协议后填写。

## 10. 论文引言草稿

多机器人系统正在进入仓储物流、柔性制造、无人机协同和服务机器人等需要密集共享空间的场景。此类系统的规划任务不仅要为每个机器人找到无碰撞路径，还必须满足速度、加速度、转向或执行器限制。经典多智能体路径规划通常采用离散位置、同步时间和单位动作时长等假设；这些假设便于组合搜索，却难以直接覆盖具有连续时间和动力学约束的实际运动。连续时间 CBS、K-CBS、db-CBS 以及冲突模型预测控制等方法已经开始弥合离散 MAPF 与连续多机器人运动规划之间的差距 [L1–L8]。

冲突搜索的关键优势是把联合规划分解为高层冲突处理和低层单机器人重规划，从而避免始终在完整联合状态空间中搜索。然而，当机器人动力学、障碍几何和时空约束共同作用时，低层仍可能成为主要瓶颈。运动原语能够把动力学可行的短时动作嵌入搜索图，并已被用于分辨率完备搜索、不连续有界搜索和多机器人协调 [L21–L33]。但有限原语并不会自动带来高效搜索：在窄通道、交叉口和高冲突密度场景中，规划器仍需测试大量目标进展有限、后续不可达或即将违反冲突约束的候选动作。

学习引导为减少这类无效展开提供了另一条路线。SaIL 通过模仿具有全局信息的 oracle 学习直接减少搜索工作量的启发策略，Neural A* 把搜索过程重写为可微模块，MPNet 及其后续工作则学习路径、采样分布或约束流形上的引导 [L36–L45]。在 MAPF 中，学习也已被用于选择 CBS 高层冲突、预测应耦合的智能体子集、选择求解器以及优化在线引导图 [L11, L17–L20]。这些结果共同说明，学习最稳妥的角色往往不是完全替代规划器，而是为已有搜索过程提供实例相关的排序或采样偏置。

与此同时，可微仿真使机器人动力学和任务损失的梯度能够直接传播到策略参数。解析策略梯度、短视界 actor–critic 和自适应视界方法在若干控制任务中显示出较高的样本效率 [L46–L55]。但相关研究也指出，一阶梯度会受到长时域、非光滑接触、局部极值和模型松弛的影响 [L47–L49, L51, L54]。更重要的是，这些方法通常以连续控制策略为最终输出；如果直接把软动作或连续动作结果映射为少数离散原语，训练目标与实际搜索动作之间会产生松弛差距。若进一步使用 top-k 或阈值永久删除动作，还可能改变基础规划器的搜索空间。

因此，现有研究之间仍存在一个具体缺口：CBS 类动力学规划器缺少利用解析动力学信息的冲突条件低层引导，而可微控制方法又没有直接优化离散原语搜索的展开效率。单纯模仿最优路径可以学习全局决策，却可能需要大量专家数据；单纯依赖短视界梯度则容易被局部几何和远期冲突误导。一个自然但尚未充分验证的问题是，二者能否作为互补监督共同训练离散原语评分器，并在不裁剪搜索空间的情况下稳定加速低层重规划。

本文提出 DiffGuide-CBS，一种冲突条件的解析—模仿混合搜索引导框架。给定当前动力学状态、目标、局部障碍和 CBS 时空约束，评分网络为完整运动原语集合产生排序分数。搜索专家提供与实际节点展开相关的全局排序监督；可微动力学在短视界内对目标进展、控制代价和冲突风险反传，为评分器提供局部结构正则。部署时，评分仅作为基础 A* 主键之后的二级排序，所有可行原语仍可进入 OPEN。因而，该学习模块不改变给定原语分辨率下的候选集合；当引导失效时，性能最多退化为更接近完整搜索，而不是因永久裁剪遗漏可行分支。

本文计划验证三个假设。第一，冲突条件排序相较于与冲突无关的排序能够减少受约束低层搜索的节点展开。第二，解析梯度正则能在有限专家数据和分布外冲突几何下改善纯模仿排序的泛化。第三，不裁剪的混合引导能够在保持基础求解成功率和路径质量的同时，降低 CBS 的低层重规划成本和端到端求解时间。实验将覆盖双积分器和 unicycle 动力学、多个地图族、机器人规模与冲突密度，并采用冻结实例、同机同线程、多个训练种子、置信区间及失败样例审计。上述实验完成前，本文不对加速幅度、优越性或全局次优界作结果性声明。

预期贡献限定为以下四点：

1. 一个面向 CBS 低层动力学重规划的冲突条件运动原语评分问题定义；
2. 一个结合搜索专家排序与短视界解析梯度的轻量训练目标；
3. 一个不永久裁剪原语、保持基础搜索空间的接入规则及其边界说明；
4. 一套同时审计搜索效率、解质量、泛化、公平性和失败模式的可复现实验协议。

## 11. 摘要转为结果型版本所需字段

完成实验后，仅在下列字段有冻结证据时替换摘要末段：

- 主测试集实例数与机器人规模；
- 相对基础 A* 的节点展开变化及 95% 置信区间；
- 相对最强学习基线的端到端时间变化；
- 成功率、SOC/makespan 的非劣性或差异；
- 双积分器到 unicycle 的跨动力学泛化结果；
- 至少一个明确失败边界。

不得用训练曲线、单一最好种子、仅成功实例的平均时间或跨语言实现的原始墙钟时间填充这些字段。
