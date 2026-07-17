#!/usr/bin/env bash
set -u
base=/home/xianyang/.t005-mamba-home/env-crocoddyl
ompl=/home/xianyang/.t005-mamba-home/ompl-1.6-prefix
root=/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter
export PATH="$base/bin:$PATH"
export CMAKE_PREFIX_PATH="$ompl:$base"
export LD_LIBRARY_PATH="$ompl/lib:$base/lib:${LD_LIBRARY_PATH:-}"
cmake -S "$root/artifacts/t005/ompl_source_attempt/find_ompl_probe" -B "$root/artifacts/t005/ompl_source_attempt/find_ompl_probe_build" -G Ninja -DCMAKE_PREFIX_PATH="$ompl:$base" >"$root/artifacts/t005/ompl_source_attempt/probe_stdout.log" 2>"$root/artifacts/t005/ompl_source_attempt/probe_stderr.log"
rc=$?
printf '%s\n' "$rc" >"$root/artifacts/t005/ompl_source_attempt/probe_exit_code.txt"
exit "$rc"
