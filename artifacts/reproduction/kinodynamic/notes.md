# T005 kinodynamic 复现状态

状态：未完成，已保存 db-CBS 与 db-LaCAM 的真实外置 CMake 尝试。

- db-CBS 官方示例候选为 `example/swap2_demo.yaml`，包含两个 `double_integrator_0` 机器人；其 README 要求从 `buildRelease/` 运行官方 benchmark。
- db-LaCAM 回退候选为 README 明示的 `example/alcove-unicycle.yaml` 2D 可视化示例；README 的 standalone 命令还要求针对实例调整配置并取消注释第三方 `src/run_dblacam.cpp` 的一行。该操作违反第三方源码只读约束，未执行。
- 两个仓库均以外置目录 `artifacts/t005/*_build/` 配置。CMake 识别到 Boost 1.91.0 后，在缺失的 `Eigen3Config.cmake` 处退出；未安装或改动系统级 Eigen3、yaml-cpp、FCL、OMPL、octomap 或 LZ4。
- 因官方二进制未生成，未运行 planner，也没有结果文件、求解指标或成功退出码。不得将本记录解释为 kinodynamic planner 的成功复现。
- 未修改任何 `third_party/` 文件、场景、CMake 文件或子模块；未执行 `git reset --hard`、`git clean`、删除操作或网络下载。
- 继续所需条件：提供一个项目隔离、与 MSYS2 UCRT ABI 兼容的 Eigen3、yaml-cpp、FCL、OMPL、octomap、LZ4 依赖前缀，或提供已具备这些依赖的 Ubuntu 22.04 构建环境；随后在外置构建目录重新执行本任务的官方 CMake 和 planner 命令。

## WSL Linux 隔离依赖尝试

- WSL Ubuntu 24.04.4 LTS 中建立了用户级 conda-forge 前缀 `/home/xianyang/.t005-mamba-home/env`，未使用 `sudo`、apt 或 Windows Conda C++ 库。
- 同一前缀的编译器为 conda-forge GCC 14.3.0，CMake 4.4.0；实际找到 Eigen 5.0.1、Boost 1.74.0、yaml-cpp 0.8.0、FCL 0.7.0、OMPL 1.5.2、OctoMap、libccd 和 LZ4 的一致 Linux 包。
- db-CBS 与 db-LaCAM 的官方 CMake 均已越过原 Windows 的 Eigen3 错误，在各自 `dynoplan/CMakeLists.txt` 的 `find_package(crocoddyl REQUIRED)` 处退出。原始 Linux 尝试分别保存在 `attempts/linux_db_cbs/` 和 `attempts/linux_db_lacam/`。
- 对同一 conda-forge channel 的依赖求解表明 Crocoddyl 需要新 Boost 版本，而本次 FCL/OMPL 组合要求 Boost 1.74；没有引入跨 ABI 预编译库，也没有通过修改第三方 CMake 绕过该要求。
- 因此仍未进行 build 或真实 planner 运行，T005 仍未完成。后续只能提供与该锁定源码兼容的 Crocoddyl 全套 Linux 前缀，或在官方支持的完整 Ubuntu 22.04/robotpkg 环境中重试。
# T005 MessagePack and db-CBS runtime continuation

## Official benchmark success

- The formally enabled `swap1_double_integrator.yaml` diagnostic case completed
  with all three output files and a feasible optimized trajectory.
- The formally enabled two-robot `swap2_double_integrator.yaml` case completed on
  its first run with solution cost 12.2 and all three output files.
- The benchmark's official `check_trajectory_multirobot` command returned zero;
  its report recorded zero maximum collision and finite goal distance.
- The earlier `swap2_demo.yaml` constraint exception is therefore specific to
  that demo execution and does not block reproduction of the enabled benchmark.
- db-LaCAM fallback was not entered because db-CBS met every T005 success gate.
- No third-party source or configuration file was changed. T100 was not started.

- MessagePack C++ header dependency was resolved without changing third-party source.
- The real `db_cbs` executable was produced successfully.
- The official two-robot `swap2_demo.yaml` was run twice with the official default
  db-CBS configuration and official motion primitives.
- Both runs aborted with exit code 134 after entering search:
  `Internal error: constraint violation in solution!`
- No non-empty solution file was produced, so T005 remains blocked and Gate G0
  remains incomplete.
- The motion archive is linked by the official db-CBS README. No license file was
  found inside that archive, so its asset license is recorded without inference as
  `NO_LICENSE_FILE_FOUND`.
- No third-party source or CMake file was modified. T100 was not started.
