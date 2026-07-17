# 开源项目下载、复现与借鉴地图

## 1. 总体原则

本项目不是把几个仓库粗暴拼接，而是给每个仓库分配清晰角色：

- 真实基线：原样编译运行，不修改；
- 方法参考：阅读训练或搜索结构；
- 可复用模块：许可证允许时，在保留声明的前提下借鉴；
- 自有实现：核心 APG 引导接口、实验管线和统一数据结构必须由本项目维护。

## 2. 必须下载的仓库

### 2.1 EECBS

仓库：`https://github.com/Jiaoyang-Li/EECBS.git`

角色：

- 离散 MAPF bounded-suboptimal 外部基线；
- 理解高层 EES、低层 focal search、冲突选择、统计输出；
- 验证 MovingAI map/scen 输入与 SoC/makespan。

使用方式：

- 保持第三方只读；
- 通过命令行运行；
- 不在 MVP 中直接改它的低层；
- USC Research License，公开发布前必须审查许可证。

### 2.2 db-CBS

仓库：`https://github.com/IMRCLab/db-CBS.git`

角色：

- 最重要的真实 kinodynamic CBS 基线；
- 借鉴运动原语、db-A*、连续碰撞、CBS 约束重规划和 benchmark 结构；
- MVP 成功后优先把策略接入该 C++ 工程。

重点阅读：

- `src/db_cbs.cpp`：高层冲突树和低层调用；
- `src/db_astar.hpp`：运动原语、A* 节点和展开；
- `scripts/utils_motion_primitives.py`：原语数据工具；
- `scripts/gen_motion_primitive_komo.py`：原语生成思路；
- `scripts/benchmark.py`：批量实验结构。

许可证：MIT。若复制或修改实质代码，必须保留 MIT 声明与原作者版权。

### 2.3 db-LaCAM

仓库：`https://github.com/IMRCLab/db-lacam.git`

角色：

- 当前强扩展性 kinodynamic 多机器人基线；
- 对比 2D/3D、任意动力学和异构团队能力；
- 借鉴 benchmark、motion primitive、dynobench 和可视化。

重点阅读：

- `src/run_dblacam.cpp`；
- `example/algorithms.yaml`；
- `scripts/benchmark.py`；
- `scripts/visualize.py`；
- `scripts/visualize_3D.py`；
- `dynobench/` 子模块。

许可证：MIT。

### 2.4 APG trajectory tracking

仓库：`https://github.com/lis-epfl/apg_trajectory_tracking.git`

角色：

- 可微分动力学策略训练的主要代码参考；
- 学习如何把动力学放进 PyTorch 图中、滚动多步并反向传播；
- 复用训练日志、课程学习、PPO/MPC 对比的组织思想。

重点阅读：

- `scripts/train_base.py`：训练公共流程；
- `scripts/train_drone.py`、`scripts/train_cartpole.py`：任务训练入口；
- `neural_control/dynamics/`：可微动力学写法；
- `baselines/ppo_baseline.py`：PPO 对照；
- `neural_control/controllers/mpc.py`：MPC 对照。

注意：在已检查的仓库根路径未确认到明确 LICENSE 文件。未人工确认许可证前，不要把大段源码复制进自己的公开仓库；优先独立重写简化版训练循环，并在文档中致谢。

## 3. 可选仓库

### 3.1 K-CBS / Multi-Robot OMPL

仓库：`https://github.com/IMRCLab/Kinodynamic-Conflict-Based-Search.git`

用途：

- sampling-based 低层和概率完备的 kinodynamic CBS 文献对照；
- 只在 db-CBS/db-LaCAM 不能覆盖某类场景时使用；
- 依赖 OMPL，工程较重，不是 MVP 的第一基线。

### 3.2 mapf-visualizer

仓库：`https://github.com/Kei18/mapf-visualizer.git`

用途：离散 EECBS 结果快速查看。连续动力学轨迹仍建议自己用 Matplotlib 动画，避免为格式适配消耗过多精力。

### 3.3 Stable-Baselines3

用途：PPO 公平基线。只用标准 PPO，不修改算法。环境必须与 APG 共享状态、动作、动力学和任务分布。

## 4. 下载策略

默认脚本使用普通 clone，而不是把第三方代码复制进自己的 `src/`。下载后必须记录 commit：

```bash
for d in third_party/*; do
  if [ -d "$d/.git" ]; then
    echo "$(basename "$d") $(git -C "$d" rev-parse HEAD)"
  fi
done
```

## 5. 代码借鉴边界

### 可以直接借鉴

- 数据字段设计；
- benchmark 脚本组织；
- 配置命名；
- MIT 项目中独立函数或结构，保留声明；
- 运动原语文件格式转换。

### 应当重新实现

- 本项目的二维双积分器；
- APG 损失和 rollout；
- APG→原语排序接口；
- 统一碰撞检测；
- Python CBS-lite/ECBS-lite；
- 统一实验日志与统计。

### 不应复制

- EECBS 大段 C++ 源码；
- 许可证不明确的 APG 大段源码；
- 论文文字、图或结果数据；
- 第三方仓库的结果表作为本地实验。

## 6. 复现记录模板

每个外部项目创建：

```text
artifacts/reproduction/<project>/
├── commit.txt
├── environment.txt
├── command.txt
├── stdout.log
├── stderr.log
├── result_files/
└── notes.md
```

`notes.md` 必须写：是否成功、修改了什么、与论文设置有何差异、哪些指标可以公平比较。
