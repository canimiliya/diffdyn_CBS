# DiffGuide-CBS 当前项目状态与下一 Gate

版本：`1.0`
校准日期：`2026-07-23`
效力：当前状态快照；不替代 `docs/07`–`docs/09` 的方法合同、阶段定义和论文实验矩阵。

## 1. 文件效力

本文件只回答当前真实进度、数据可用性和唯一允许的下一步状态：

- `docs/07_FROZEN_RESEARCH_CONTRACT_V1.md`：研究方法与边界合同；
- `docs/08_ENGINEERING_STAGES_AND_ACCEPTANCE_GATES.md`：阶段与 Gate 合同；
- `docs/09_TIERED_PUBLICATION_EXPERIMENT_MATRIX.md`：论文规模实验矩阵；
- 本文件：当前实际状态和唯一执行约束。

当旧文档出现“当前任务”“下一项任务”或 APG/PPO 主线描述时，以本文件、`TASKS.md` 顶部和 `PROJECT_STATUS.md` 顶部为准。

## 2. 当前状态表

| 阶段 | 状态 | 当前含义 |
|---|---|---|
| R0 | `PASS` | 搜索基础、Anchor、有限图、状态、预算和累计冲突合同已完成 |
| PLAN-REV-1 | `PASS` | Idea-first 路线已冻结；这不是核心 Idea 成功证据 |
| V1-1 | `PASS` | 非学习 FOCAL 控制组已完成 |
| V1-2R | `PASS_WITH_LIMITATION` | 数据可作快速 MVP 候选，但不是论文级完全冻结数据 |
| V1-3 | `LOCKED` | 未获高级总控任务卡，不得执行 Value-only 训练 |
| V1-4 | `BLOCKED_BY_OFFLINE_GATE` | 等待最小离线 Idea Gate |
| V2 | `BLOCKED_BY_V1_GATE` | 不得提前进入多机器人互补性验证 |
| P1-P5 | `BLOCKED_BY_IDEA_MVP` | 不得进入论文规模工程 |
| Q1 | `BLOCKED` | 不得进行一区升级验证 |

## 3. V1-2R 已确认事实

V1-2R 的终止状态机已将 A 限定为 `OPTIMAL_PROVEN`，E 限定为 `INFEASIBLE_PROVEN`；预算或墙钟截断只能进入 B/C/D。Pilot 使用 train-only 任务和预算 `3000/10000/30000/50000`，正式选择预算为 `30000`。

正式任务数 Train/Validation/Test=`180/60/120`，样本数=`1611/537/1074`，总计 `3222`。正式 JSONL 标签 A/B/C/D/E=`2484/342/0/180/216`。正式行内唯一值包括：

- 行级 generator config hash：`2a7317b0929a59078f497aa41e6337b3eaf27720c14de87d8a875bb9036f4f09`；
- label contract：`continuation-label-v2`；
- oracle commit：`791711722303ca8cc82cc82f0f020e58f0b49685`；
- split 泄漏、重复键和 spot-check 分类/schema 错误：`0`；
- 全量测试摘要：`566 passed, 7 skipped`；`compileall` 已通过。

## 4. V1-2R 限制与数据状态

数据状态统一记录为：

```text
DATA_READY_WITH_LIMITATIONS
```

限制必须保留，不得升级为无条件 `PASS`：

1. 冻结文件、Pilot freeze 和审计摘要使用 generator config hash `f1c8ca2951310a06dbe7e45442122ead8a7d9e79dd4327c70c62ee95157bc793`，正式 JSONL 行级 hash 为 `2a7317b0929a59078f497aa41e6337b3eaf27720c14de87d8a875bb9036f4f09`，两者尚未逐字段解释；
2. 正式数据行未逐行保存 `optimality_proven` 和 `infeasibility_proven` 两个 proof boolean；
3. 缓存独立重跑次数没有明确持久化；
4. 尚未完成全量正式数据的独立串行重建、并行重建及最终 hash 对照；
5. pytest 摘要缺少完整 skipped 名称、warning 和启动 commit 的原始现场。

因此该数据可以作为快速 Idea MVP 的候选输入，但暂不能称为论文级完全冻结数据，也不能据此宣称核心 Idea 已验证。

## 5. 核心 Idea 状态

```text
CORE_IDEA = NOT_EVALUATED
OFFLINE_VALUE_SIGNAL = NOT_EVALUATED
ONLINE_FOCAL_SIGNAL = NOT_EVALUATED
SUPERIORITY_TO_GEOMETRY = NOT_EVALUATED
SUPERIORITY_TO_CONSTRAINT_RISK = NOT_EVALUATED
TIER_2_POTENTIAL = NOT_EVALUATED
TIER_1_POTENTIAL = NOT_EVALUATED
```

当前冻结研究问题是：节点级剩余代价 Value-only 模型能否只在合法 FOCAL 内改变节点选择，并减少搜索工作量，同时不降低成功率、安全性和路径质量。APG/PPO 原语评分、旧 R0/V1-1 当前任务表述和旧 APG/PPO 主线均标记为 `HISTORICAL / SUPERSEDED`，不能作为当前核心方法或唯一任务。

## 6. 当前执行状态

```text
CURRENT_EXECUTION_TASK = NONE
NEXT_TASK = WAITING_FOR_CONTROLLER_TASK_CARD
```

没有高级总控发布的新任务卡时，Agent 不得自行：

- 训练 Value 模型或启动 V1-3；
- 接入在线 Value-only FOCAL；
- 运行 V1-4、V2、CBS、多机器人或论文规模实验；
- 扩大数据、重新生成数据、解释 hash 后手工改数据；
- 发布 G0、G1、G2 或宣称 `IDEA_GO`。

## 7. 可能路线（不是授权任务）

仅允许记录以下候选路线，实际执行必须等待新的任务卡：

```text
G0 最小数据前置核验
  → G1 最小离线学习 Gate
  → 若离线有信号，再进入 G2 最小在线 FOCAL Gate
  → IDEA_GO / IDEA_REDESIGN_ONCE / IDEA_NO_GO
```

Idea 未验证前，不继续生成大型正式数据，不进入多机器人，不做复杂模型或论文规模复现。离线无信号时停止在线路线；在线无法超过 Geometry/ConstraintRisk 时停止当前核心路线。

## 8. 权威入口

新 Agent 的最小阅读顺序为：`AGENTS.md` → `README.md` → `docs/07` → `docs/08` → `docs/09` → 本文件 → `TASKS.md` → `PROJECT_STATUS.md`。V1-2R 证据入口为 `artifacts/v1_2r_continuation_dataset/`，状态同步审计入口为 `artifacts/project_state_sync/DIFFGUIDE_CBS_AUTHORITATIVE_SYNC.md`。
