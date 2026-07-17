# PROJECT_STATUS

## 当前 Gate

`G0：项目与第三方代码初始化（T001 已完成）`

## 最近一次成功命令

```powershell
.venv/Scripts/python.exe scripts/verify_third_party.py --output third_party/THIRD_PARTY_MANIFEST.json
```

结果：六个仓库全部通过目录、Git、SHA、README、许可证来源和 submodule 校验。

## 已完成

- [x] 第三方仓库下载并固定 commit
- [x] Python 环境建立
- [x] 基础单元测试框架建立
- [ ] APG 官方最小示例复现
- [ ] EECBS 官方小实例复现
- [ ] db-CBS 或 db-LaCAM 官方示例复现

## 当前阻塞

暂无。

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

执行 T002：正式记录第三方 commit、许可证和可运行状态；不得提前进行 T003。
