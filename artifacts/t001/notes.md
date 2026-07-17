# T001 下载尝试记录

## 范围

- 只下载和验证第三方仓库，没有编译、复现或修改第三方源码。
- T002 保持未开始；本文件中的许可证与 SHA 仅用于 T001 下载完整性判断。

## 脚本安全修复

- 对 clone 和 submodule 各自动重试一次。
- 已有仓库必须能读取干净工作区；非 Git 同名目录不会被覆盖。
- GitHub SSH submodule URL 仅在命令上下文改写为 HTTPS，不修改第三方 `.gitmodules`。
- submodule 使用 `--depth 1`，只获取父仓库锁定的 commit，避免下载无关历史。
- 单仓库失败后继续尝试其他仓库；最终统一返回失败码。
- 锁定文件通过临时文件生成后原子替换，不在下载中途截断旧结果。

## 最终结果

- 网络恢复：系统环境代理 `127.0.0.1:7890` 可用；用户全局 Git 代理仍指向失效的 `127.0.0.1:7897`，未修改全局配置。
- 成功下载并锁定：EECBS、db-CBS、db-LaCAM、APG trajectory tracking、K-CBS、mapf-visualizer。
- db-CBS、db-LaCAM 和 mapf-visualizer 的递归 submodule 均完整初始化。
- 地址核对：保留项目锁定的 IMRCLab K-CBS 与 Kei18 mapf-visualizer；aria K-CBS HEAD 不同，Jiaoyang MAPF-Visualizer 返回仓库不存在。
- 独立验证器六项全部返回 `success`，commit 与 `THIRD_PARTY_COMMITS.txt` 一致。
- 许可证：EECBS 为 USC Research License；db-CBS 与 db-LaCAM 为 MIT；K-CBS 为 BSD-3-Clause；mapf-visualizer 为 MIT；APG 为 `NO_LICENSE_FILE_FOUND`。
- T001 达到原始验收标准；没有编译第三方项目，也没有开始 T002。

完整状态见 `third_party/THIRD_PARTY_MANIFEST.json`；原始错误见本目录各日志。
