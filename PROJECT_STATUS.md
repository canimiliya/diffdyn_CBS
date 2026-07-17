# PROJECT_STATUS

## 当前 Gate

`G0：项目与第三方代码初始化（T004 已完成；T005 因外部 C++ 依赖阻塞，尚未通过）`

## 最近一次成功命令

```powershell
.venv/Scripts/python.exe scripts/verify_third_party.py --output third_party/THIRD_PARTY_MANIFEST.json
```

结果：六个仓库全部通过目录、Git、SHA、README、许可证来源和 submodule 校验。

## 已完成

- [x] 第三方仓库下载并固定 commit
- [x] Python 环境建立
- [x] 基础单元测试框架建立
- [x] APG 官方最小示例复现
- [x] EECBS 官方小实例复现
- [ ] db-CBS 或 db-LaCAM 官方示例复现

## 当前阻塞

- T005 已真实尝试 db-CBS 和 db-LaCAM 的官方外置 CMake 配置。两者均识别到 Boost 1.91.0，随后在 `find_package(Eigen3 REQUIRED)` 缺少 `Eigen3Config.cmake` 时退出；尚未生成 planner 二进制，不能伪造运行结果。
- db-LaCAM README 的 standalone 路径还要求针对实例修改配置并取消注释第三方 `src/run_dblacam.cpp`；这与第三方源码只读约束冲突，未执行。
- 未安装或改动系统级 Eigen3、yaml-cpp、FCL、OMPL、octomap、LZ4；继续需要项目隔离且 ABI 兼容的依赖前缀，或具备这些依赖的 Ubuntu 22.04 环境。

## T005 阶段性证据

- 状态、原始 CMake stdout/stderr 与说明：`artifacts/reproduction/kinodynamic/`。
- db-CBS 尝试：锁定 commit `220fc05c8f9dfe41ce02fa0d6bffea9eb71886a6`，官方 `example/swap2_demo.yaml` 两机器人示例；外置配置退出码为 1。
- db-LaCAM 回退尝试：锁定 commit `91dbf49239179280fc85789509811eac04a3d1a7`，README 指明的 `example/alcove-unicycle.yaml` 2D 示例；外置配置退出码为 1。
- 自动校验：`scripts/verify_t005_kinodynamic_reproduction.py` 与 `tests/test_t005_kinodynamic_reproduction.py`；其验证已保存的阻塞证据、锁定 SHA、MIT 许可证、日志路径和第三方工作区清洁性，不把阻塞状态误报为成功。
- 命令、环境、依赖清单和测试输出：`artifacts/t005/`。
- T005 仍未完成，G0 仍未通过；本轮未启动 T100 或后续任务。

## T004 证据

- 复现模式：`minimal_forward_backward`；官方完整训练入口先行尝试，但缺少安全缩短训练和重定向输出的 CLI 参数，且公共导入链缺少 `scikit-learn`，因此转入保底路径。
- 官方调用：`CartpoleDynamics` 与 `Net` 均从 `third_party/apg_trajectory_tracking/` 导入；4 步 rollout 后完成状态损失、backward 和 SGD 更新。
- 环境：Python 3.10.20、PyTorch 2.9.1、CasADi 3.7.2、CPU。隔离环境为 `.venv-apg-runtime/`；PyTorch 仅通过临时只读路径复用既有 `drones` 环境。
- 结果：loss `0.3717883229255676`，gradient norm `4.108252442261498`，10 个参数梯度非零，梯度有限，optimizer step 改变参数。
- 状态、命令和原始日志：`artifacts/reproduction/apg/`。
- 自动校验：`scripts/verify_t004_apg_reproduction.py`、`tests/test_t004_apg_reproduction.py`。
- 许可证边界：APG 仍为 `NO_LICENSE_FILE_FOUND`；只导入和运行官方代码，未复制源码或修改第三方仓库。

## T003 证据

- 复现状态：`artifacts/reproduction/eecbs/reproduction_status.json`。
- 输入：`third_party/EECBS/random-32-32-20.map` 与 `random-32-32-20-random-1.scen` 的前 4 个官方场景行。
- 命令：外置 EECBS 二进制以 `-k 4 -t 60 --suboptimality=1.2` 运行；完整命令见 `artifacts/reproduction/eecbs/command.txt`。
- 结果：退出码 0，求解成功；runtime 0.004 秒，solution cost 101，高层 expanded/generated 为 1/1，低层 expanded/generated 为 472/1011。官方 CSV 未提供 makespan，记录为 `null`。
- 日志和结果：`artifacts/reproduction/eecbs/`，包含原始 stdout、stderr、CSV、路径文件、输入 SHA256、环境和说明。
- 自动校验：`scripts/verify_t003_eecbs_reproduction.py`、`tests/test_t003_eecbs_reproduction.py`。
- 限制：这是离散 MAPF 外部参考，不是连续动力学规划复现，也不支持关于 DiffGuide-CBS 或 APG 的性能结论。

## T002 证据

- 结构化运行状态：`third_party/THIRD_PARTY_RUNTIME_STATUS.json`，与 T001 manifest 的目录、commit、地址和许可证交叉校验。
- 自动校验：`scripts/verify_t002_runtime_status.py`、`tests/test_t002_runtime_status.py`。
- 日志与命令：`artifacts/t002/`。
- 设计决定：仅在 `artifacts/t002/` 外置构建目录执行无场景探测；不修改第三方源码，不安装额外依赖，不运行 EECBS 实例、APG 训练或 kinodynamic 示例。
- 运行结果：EECBS 已成功编译并打印 CLI 帮助；APG、db-CBS、db-LaCAM、K-CBS 的阻断原因均写入状态文件和原始日志；mapf-visualizer 为可选可视化器，未在源树内构建。

## T001 证据

- 安全修正版：`scripts/bootstrap_third_party.sh`。
- 自动校验：`scripts/verify_third_party.py`、`tests/test_third_party_bootstrap.py`。
- 版本锁定：`third_party/THIRD_PARTY_COMMITS.txt`。
- 状态清单：`third_party/THIRD_PARTY_MANIFEST.json`，六个仓库均为 `success`。
- 日志：`artifacts/t001/`。
- 主仓库 SHA：EECBS `06ec70585dc4ad73177580a4ef91138335fd4d24`；db-CBS `220fc05c8f9dfe41ce02fa0d6bffea9eb71886a6`；db-LaCAM `91dbf49239179280fc85789509811eac04a3d1a7`；APG `76fd27ac08450c4ea3c01cb633a58a892129469c`；K-CBS `a30772771cbf491676ca05ec04cd6646b4bad9c5`；mapf-visualizer `22f25eb559c3ae392eb97c18e6fc3129cf30d056`。
- 许可证：EECBS 为 USC Research License；db-CBS 与 db-LaCAM 为 MIT；K-CBS 为 BSD-3-Clause；mapf-visualizer 为 MIT；APG 未发现许可证文件，记录为 `NO_LICENSE_FILE_FOUND`。
- 测试：`5 passed`；独立第三方校验退出码为 0。
- 网络处理：仅对下载命令使用 `127.0.0.1:7890`，未修改用户全局 Git 代理。

## T000 证据

- Git：仓库已在 `main` 分支初始化。
- 环境：项目内 `.venv`，Python 3.13.9；完整版本见 `artifacts/t000/environment.txt` 和 `pip_freeze.txt`。
- 测试：`tests/test_project_setup.py` 验证包导入和基础目录。
- 日志：`artifacts/t000/dependency_install.log`、`pip_check.log`、`editable_install.log`、`import_check.log`、`pytest.log`。
- 可复制命令：`artifacts/t000/command.txt`。
- 保守处理：外层目录仅有 ZIP，因此仓库建立在解包后的 `diffdyn_cbs_mvp_starter/`；Windows 默认 `python` 为无效占位程序，改用 `D:/ANACONDA/python.exe` 创建 `.venv`。WSL2 缺少 pip，T000 未修改系统级 WSL 环境。
- 后续风险：当前 PyTorch 为 CPU 版；不阻塞初始化，但训练前需确认是否需要 CUDA 环境。

## 下一项唯一任务

继续 T005：在可用的隔离依赖前缀或 Ubuntu 22.04 依赖环境中重新执行 db-CBS；若仍不可行，再完成 db-LaCAM 的官方 2D 示例。本轮未启动后续任务。
