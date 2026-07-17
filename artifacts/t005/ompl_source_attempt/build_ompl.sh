#!/usr/bin/env bash
set -eu
base=/home/xianyang/.t005-mamba-home/env-crocoddyl
prefix=/home/xianyang/.t005-mamba-home/ompl-1.6-prefix
source=/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter/artifacts/t005/ompl_source_attempt/source
build=/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter/artifacts/t005/ompl_source_attempt/ompl_build
log=/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter/artifacts/t005/ompl_source_attempt
export PATH="$base/bin:$PATH"
export CMAKE_PREFIX_PATH="$base"
export LD_LIBRARY_PATH="$base/lib:${LD_LIBRARY_PATH:-}"
export PKG_CONFIG_PATH="$base/lib/pkgconfig:$base/share/pkgconfig"
{
  command -v cmake
  command -v ninja
  command -v cc
  command -v c++
  command -v gcc
  command -v g++
  cmake --version
  c++ --version
} >"$log/toolchain.txt" 2>&1
cmake -S "$source" -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$prefix" -DCMAKE_PREFIX_PATH="$base" -DCMAKE_C_COMPILER="$(command -v cc)" -DCMAKE_CXX_COMPILER="$(command -v c++)" -DOMPL_BUILD_DEMOS=OFF -DOMPL_BUILD_TESTS=OFF -DOMPL_BUILD_PYBINDINGS=OFF -DOMPL_BUILD_PYTESTS=OFF -DOMPL_REGISTRATION=OFF >"$log/configure_stdout.log" 2>"$log/configure_stderr.log"
printf '%s\n' "$?" >"$log/configure_exit_code.txt"
cmake --build "$build" --parallel 2 >"$log/build_stdout.log" 2>"$log/build_stderr.log"
printf '%s\n' "$?" >"$log/build_exit_code.txt"
cmake --install "$build" >"$log/install_stdout.log" 2>"$log/install_stderr.log"
printf '%s\n' "$?" >"$log/install_exit_code.txt"
