# DiffGuide-CBS 文档一致性审计

审计日期：`2026-07-23`
审计范围：当前入口、状态、路线和历史标记文档
执行方式：只读文本扫描 + Git diff 审计；未运行实验，未修改代码、测试、数据或 JSONL。

## 1. 扫描关键词

扫描了以下容易造成当前状态误读的旧表述：

```text
当前唯一任务为 R0-1
当前唯一下一项任务为 V1-1
APG 引导是否比 PPO
V1-2R = PASS / V1-2R: PASS
当前完成度约为 27% / 31%
```

## 2. 扫描结果

| 文档范围 | 命中类型 | 处理结果 |
|---|---|---|
| `README.md`、`TASKS.md`、`PROJECT_STATUS.md` 顶部、`docs/10`、`docs/11`、`项目全局速览.md`、`AGENTS.md` | 当前冲突关键词 | 均已修复或统一为当前状态 |
| `docs/06_LITERATURE_TOPIC_SELECTION_AND_DRAFT.md` | APG/PPO、旧选题和旧任务叙述 | 顶部增加 `HISTORICAL_TOPIC_DRAFT`，允许保留历史内容 |
| `PROJECT_STATUS.md` 后部 | 旧阶段“下一项任务”文字 | 保留原始证据，位于“历史状态记录”或“历史下一项任务”章节，不覆盖顶部权威状态 |
| `artifacts/project_state_sync/CORE_MD_INDEX.md`、`DIFFGUIDE_CBS_AUTHORITATIVE_SYNC.md` | 早期审计对旧冲突的原样记录 | 属于审计证据，不是当前状态入口，未删除或篡改 |
| `docs/07`–`docs/09` | 方法、阶段和投稿矩阵中的计划性描述 | 不属于当前状态快照；按任务要求未修改 |

## 3. 最终状态

```text
P0/P1 当前状态冲突 = 0
历史文件旧表述 = 保留且有明确历史标记或审计上下文
用户历史证据 = 未删除
代码/测试/数据/JSONL = 未修改
```

当前入口统一指向：`docs/11_CURRENT_PROJECT_STATE_AND_NEXT_GATE.md`。

## 4. Git 与验证记录

- `git diff --check`：通过；
- `.venv\Scripts\python.exe -m compileall src`：通过，退出码 `0`；
- 系统 PATH 中 `python` 不可用，未因此修改环境或新增依赖；
- 允许修改的文档之外未发现变更；
- 未执行全量 pytest、训练、数据生成、V1-3、在线 FOCAL、CBS 或多机器人实验。
