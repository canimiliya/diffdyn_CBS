# 当前 Git 与进程现场

审计开始：`2026-07-23T08:17:01.5179406+08:00`。本文件只记录现场，不修改现有项目状态。

## 仓库与环境

- 仓库绝对路径：`D:/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter`
- `git rev-parse --is-inside-work-tree`：`true`
- 分支：`main`
- 初始 HEAD：`537f8ef73e6e0226b7a67c85bb43bd8be725c801`
- 当前 HEAD：`537f8ef73e6e0226b7a67c85bb43bd8be725c801`
- 远程：`git remote -v` 无输出，当前未配置 Git remote
- OS：Windows NT 10.0.19045.0；PowerShell 5.1
- Python：`D:/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter/.venv/Scripts/python.exe`，Python 3.13.9（Anaconda build，64-bit）

## V1-2R 提交可达性

| commit | 标题 | 可达性 | 修改类型 |
|---|---|---|---|
| `7917117` | `V1-2R repair continuation termination and label proofs` | 可达 | 搜索终止事实、continuation 合同、生成器接口、自动测试 |
| `090d52c` | `V1-2R regenerate clean frozen continuation dataset` | 可达 | 新数据目录、manifest、Pilot、审计、重建证据、生成器及证据测试 |
| `537f8ef` | `V1-2R freeze repaired dataset evidence` | 可达且为 HEAD | 状态文档、回归摘要、回归日志 |

## 工作区

审计开始时 `git diff --stat` 和 `git diff --cached --stat` 均为空；无已跟踪代码修改、无 staged 修改。工作区为 `DIRTY`，原因是以下 6 个用户原有未跟踪文件：

1. `AI导师提示词.md`
2. `diffdyn_cbs_mvp_starter - 快捷方式.lnk`
3. `docs/06_LITERATURE_TOPIC_SELECTION_AND_DRAFT.md`
4. `学习总纲与进度表.md`
5. `学习记录模板.md`
6. `项目全局速览.md`

这些文件在 V1-2R 三个提交的提交清单中均未被添加或修改；`GIT_STATE_BEFORE.txt` 以及提交前现场说明它们已存在。没有对它们执行写入、暂存、删除或移动。同步报告生成后，预期还会有本目录 4 个新的未跟踪 Markdown 文件；它们是本次任务唯一允许新增的文件。

## 项目进程

按仓库绝对路径、`pytest`、`run_v1_2`、`run_v1_2r`、`continuation_dataset` 查询 `Win32_Process`，未发现仍在运行的项目 Python、pytest、数据生成器或后台 shell 任务。查询时可见的 PowerShell 是本次审计命令自身，不计为项目进程。

结论：没有待终止进程，也没有证据显示当前正在写入数据。

## 不完整生成物与数据现场

- V1-2R 三个 JSONL 文件存在且 SHA-256 与 `dataset/dataset_hashes.json` 匹配。
- 3222 行实际数据完整可读；任务数 180/60/120，样本数 1611/537/1074。
- 旧 `artifacts/v1_2_continuation_dataset/` 仍存在，V1-2R 写入独立新目录；未发现旧目录被原地替换的 Git 证据。
- 未发现正在生成或只写了一半的 V1-2R 正式 JSONL。
- 发现并记录一个证据不完整项：冻结 manifest/Pilot freeze 使用 `f1c8ca…`，正式行级 provenance 使用 `2a7317…`。

## 是否适合启动新任务

本现场没有运行中的项目进程，也没有未提交代码修改；但工作区有用户文件和本次同步输出，且 V1-2R provenance hash 存在未解释冲突。因此本文件只提供状态事实，不授权启动训练、V1-3、V1-MVP 或任何路线。
