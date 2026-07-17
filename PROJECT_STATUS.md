# PROJECT_STATUS

## 当前 Gate

`G0：项目与第三方代码初始化（T000 已完成）`

## 最近一次成功命令

```powershell
.venv/Scripts/python.exe -m pytest -q
```

结果：`2 passed`。

## 已完成

- [ ] 第三方仓库下载并固定 commit
- [x] Python 环境建立
- [x] 基础单元测试框架建立
- [ ] APG 官方最小示例复现
- [ ] EECBS 官方小实例复现
- [ ] db-CBS 或 db-LaCAM 官方示例复现

## 当前阻塞

暂无。

## T000 证据

- Git：仓库已在 `main` 分支初始化。
- 环境：项目内 `.venv`，Python 3.13.9；完整版本见 `artifacts/t000/environment.txt` 和 `pip_freeze.txt`。
- 测试：`tests/test_project_setup.py` 验证包导入和基础目录。
- 日志：`artifacts/t000/dependency_install.log`、`pip_check.log`、`editable_install.log`、`import_check.log`、`pytest.log`。
- 可复制命令：`artifacts/t000/command.txt`。
- 保守处理：外层目录仅有 ZIP，因此仓库建立在解包后的 `diffdyn_cbs_mvp_starter/`；Windows 默认 `python` 为无效占位程序，改用 `D:/ANACONDA/python.exe` 创建 `.venv`。WSL2 缺少 pip，T000 未修改系统级 WSL 环境。
- 后续风险：当前 PyTorch 为 CPU 版；不阻塞初始化，但训练前需确认是否需要 CUDA 环境。

## 下一项唯一任务

执行 T001：运行 `scripts/bootstrap_third_party.sh`，只下载第三方项目，不提前开展复现或算法实现。
