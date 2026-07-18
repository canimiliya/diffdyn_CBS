#!/usr/bin/env bash
set -u
base=/home/xianyang/.t005-mamba-home/env-crocoddyl
ompl=/home/xianyang/.t005-mamba-home/ompl-1.6-prefix
root=/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter
msgpack="$root/artifacts/t005/msgpack_attempt/source/include"
build="$root/artifacts/t005/msgpack_attempt/db_cbs_build"
log="$root/artifacts/t005/msgpack_attempt"
export PATH="$base/bin:$PATH"
export CMAKE_PREFIX_PATH="$ompl:$base"
export LD_LIBRARY_PATH="$ompl/lib:$base/lib:${LD_LIBRARY_PATH:-}"
export PKG_CONFIG_PATH="$ompl/lib/pkgconfig:$base/lib/pkgconfig:$base/share/pkgconfig"
export CPATH="$msgpack${CPATH:+:$CPATH}"
{
  printf 'PATH=%s\n' "$PATH"
  printf 'CMAKE_PREFIX_PATH=%s\n' "$CMAKE_PREFIX_PATH"
  printf 'LD_LIBRARY_PATH=%s\n' "$LD_LIBRARY_PATH"
  printf 'PKG_CONFIG_PATH=%s\n' "$PKG_CONFIG_PATH"
  printf 'CPATH=%s\n' "$CPATH"
  printf 'cc=%s\n' "$(command -v cc)"
  printf 'c++=%s\n' "$(command -v c++)"
  c++ --version
} >"$log/db_cbs_environment.txt" 2>&1
cmake -S "$root/third_party/db-CBS" -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="$ompl:$base" -DCMAKE_C_COMPILER="$(command -v cc)" -DCMAKE_CXX_COMPILER="$(command -v c++)" -DEIGEN3_INCLUDE_DIR="$base/include/eigen3" >"$log/db_cbs_configure_stdout.log" 2>"$log/db_cbs_configure_stderr.log"
rc=$?
printf '%s\n' "$rc" >"$log/db_cbs_configure_exit_code.txt"
exit "$rc"
