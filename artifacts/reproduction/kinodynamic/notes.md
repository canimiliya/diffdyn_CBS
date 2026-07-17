# T005 kinodynamic 复现状态

状态：未完成，已保存 db-CBS 与 db-LaCAM 的真实外置 CMake 尝试。

- db-CBS 官方示例候选为 `example/swap2_demo.yaml`，包含两个 `double_integrator_0` 机器人；其 README 要求从 `buildRelease/` 运行官方 benchmark。
- db-LaCAM 回退候选为 README 明示的 `example/alcove-unicycle.yaml` 2D 可视化示例；README 的 standalone 命令还要求针对实例调整配置并取消注释第三方 `src/run_dblacam.cpp` 的一行。该操作违反第三方源码只读约束，未执行。
- 两个仓库均以外置目录 `artifacts/t005/*_build/` 配置。CMake 识别到 Boost 1.91.0 后，在缺失的 `Eigen3Config.cmake` 处退出；未安装或改动系统级 Eigen3、yaml-cpp、FCL、OMPL、octomap 或 LZ4。
- 因官方二进制未生成，未运行 planner，也没有结果文件、求解指标或成功退出码。不得将本记录解释为 kinodynamic planner 的成功复现。
- 未修改任何 `third_party/` 文件、场景、CMake 文件或子模块；未执行 `git reset --hard`、`git clean`、删除操作或网络下载。
- 继续所需条件：提供一个项目隔离、与 MSYS2 UCRT ABI 兼容的 Eigen3、yaml-cpp、FCL、OMPL、octomap、LZ4 依赖前缀，或提供已具备这些依赖的 Ubuntu 22.04 构建环境；随后在外置构建目录重新执行本任务的官方 CMake 和 planner 命令。
