#!/usr/bin/env bash
set -u
base=/home/xianyang/.t005-mamba-home/env-crocoddyl
ompl=/home/xianyang/.t005-mamba-home/ompl-1.6-prefix
root=/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter
include="$root/artifacts/t005/msgpack_attempt/source/include"
probe="$root/artifacts/t005/msgpack_attempt/probe"
export PATH="$base/bin:$PATH"
export LD_LIBRARY_PATH="$ompl/lib:$base/lib:${LD_LIBRARY_PATH:-}"
{
  command -v c++
  c++ --version
} >"$root/artifacts/t005/msgpack_attempt/probe_toolchain.txt" 2>&1
c++ -std=c++17 -I"$include" "$probe/msgpack_probe.cpp" -o "$probe/msgpack_probe" >"$root/artifacts/t005/msgpack_attempt/probe_compile_stdout.log" 2>"$root/artifacts/t005/msgpack_attempt/probe_compile_stderr.log"
rc=$?
printf '%s\n' "$rc" >"$root/artifacts/t005/msgpack_attempt/probe_compile_exit_code.txt"
if [ "$rc" -ne 0 ]; then exit "$rc"; fi
"$probe/msgpack_probe" >"$root/artifacts/t005/msgpack_attempt/probe_run_stdout.log" 2>"$root/artifacts/t005/msgpack_attempt/probe_run_stderr.log"
rc=$?
printf '%s\n' "$rc" >"$root/artifacts/t005/msgpack_attempt/probe_run_exit_code.txt"
exit "$rc"
