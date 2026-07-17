# T000 初始化说明

- 输入：解包后的 DiffGuide-CBS MVP 启动文件。
- 输出：Git 仓库、Python 虚拟环境、pytest、最小 `src/`/`tests/`/`artifacts/`/`runs/` 目录。
- 失败条件：虚拟环境或依赖安装失败、pytest 失败、Git 提交失败。
- 最小测试：包可导入，且架构文档要求的基础顶层目录存在。
- 保守决策：当前 Windows `python` 命令命中不可用的 Microsoft Store 占位程序，因此使用已安装的 `D:/ANACONDA/python.exe` 创建项目内 `.venv`。
- 环境选择：README 推荐 WSL2 或 Ubuntu 22.04；本机 WSL2 为 Ubuntu 24.04 且缺少 pip。为避免在 T000 修改系统级 WSL 包，采用 Windows 项目内虚拟环境。
- 依赖记录：`requirements-mvp.txt` 未固定版本；本次实际版本保存在 `pip_freeze.txt`，避免把版本固定策略扩展到 T000 之外。
- 硬件记录：机器有 NVIDIA GeForce GTX 1650，但本次安装的 PyTorch 为 CPU 版；这不影响 T000，训练任务开始前需重新评估是否安装 CUDA 版。
- 初始状态差异：外层工作目录只有启动 ZIP，已解包到 `diffdyn_cbs_mvp_starter/` 并在该目录初始化仓库；初始 `PROJECT_STATUS.md` 已写“下一项为 T001”，但 `TASKS.md` 的 T000 尚未完成，因此以任务清单为准。
- Git 身份：本机没有可用的 Git 提交身份；为完成用户要求的独立本地提交，仅在本仓库设置 `DiffGuide-CBS Agent <diffguide-cbs@local>`，未修改全局配置。
- 范围限制：未执行第三方下载，未实现 APG、CBS、多机器人规划或动画。
- 验证结果：`pip check` 通过；pytest 共 2 项测试，全部通过。
