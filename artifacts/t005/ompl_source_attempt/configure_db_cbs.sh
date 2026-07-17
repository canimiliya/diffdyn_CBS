#!/usr/bin/env bash
set -u
base=/home/xianyang/.t005-mamba-home/env-crocoddyl
ompl=/home/xianyang/.t005-mamba-home/ompl-1.6-prefix
root=/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter
build="$root/artifacts/t005/ompl_source_attempt/db_cbs_build"
log="$root/artifacts/t005/ompl_source_attempt"
export PATH="$base/bin:$PATH"
export CMAKE_PREFIX_PATH="$ompl:$base"
export LD_LIBRARY_PATH="$ompl/lib:$base/lib:${LD_LIBRARY_PATH:-}"
export PKG_CONFIG_PATH="$ompl/lib/pkgconfig:$base/lib/pkgconfig:$base/share/pkgconfig"
cmake -S "$root/third_party/db-CBS" -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="$ompl:$base" -DCMAKE_C_COMPILER="$(command -v cc)" -DCMAKE_CXX_COMPILER="$(command -v c++)" -DEIGEN3_INCLUDE_DIR="$base/include/eigen3" >"$log/db_cbs_configure_stdout.log" 2>"$log/db_cbs_configure_stderr.log"
rc=$?
printf '%s\n' "$rc" >"$log/db_cbs_configure_exit_code.txt"
exit "$rc"
