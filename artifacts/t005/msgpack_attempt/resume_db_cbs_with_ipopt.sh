#!/usr/bin/env bash
set -u
base=/home/xianyang/.t005-mamba-home/env-crocoddyl
ompl=/home/xianyang/.t005-mamba-home/ompl-1.6-prefix
crypt=/home/xianyang/.t005-mamba-home/libxcrypt-prefix
ipopt=/home/xianyang/.t005-mamba-home/ipopt-prefix
root=/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter
msgpack="$root/artifacts/t005/msgpack_attempt/source/include"
log="$root/artifacts/t005/msgpack_attempt"
export PATH="$base/bin:$PATH"
export CPATH="$msgpack:$crypt/include${CPATH:+:$CPATH}"
export LIBRARY_PATH="$ipopt/lib:$crypt/lib${LIBRARY_PATH:+:$LIBRARY_PATH}"
export LD_LIBRARY_PATH="$ompl/lib:$base/lib:$crypt/lib:$ipopt/lib:${LD_LIBRARY_PATH:-}"
cmake --build "$root/artifacts/t005/msgpack_attempt/db_cbs_build" --parallel 2 >"$log/db_cbs_ipopt_resume_stdout.log" 2>"$log/db_cbs_ipopt_resume_stderr.log"
rc=$?
printf '%s\n' "$rc" >"$log/db_cbs_ipopt_resume_exit_code.txt"
exit "$rc"
