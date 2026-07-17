#!/usr/bin/env bash
set -u
base=/home/xianyang/.t005-mamba-home/env-crocoddyl
ompl=/home/xianyang/.t005-mamba-home/ompl-1.6-prefix
root=/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter
log="$root/artifacts/t005/ompl_source_attempt"
export PATH="$base/bin:$PATH"
export CMAKE_PREFIX_PATH="$ompl:$base"
export LD_LIBRARY_PATH="$ompl/lib:$base/lib:${LD_LIBRARY_PATH:-}"
cmake --build "$root/artifacts/t005/ompl_source_attempt/db_cbs_build" --parallel 2 >"$log/db_cbs_build_stdout.log" 2>"$log/db_cbs_build_stderr.log"
rc=$?
printf '%s\n' "$rc" >"$log/db_cbs_build_exit_code.txt"
exit "$rc"
