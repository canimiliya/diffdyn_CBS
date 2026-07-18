#!/usr/bin/env bash
set -u
base=/home/xianyang/.t005-mamba-home/env-crocoddyl
ompl=/home/xianyang/.t005-mamba-home/ompl-1.6-prefix
crypt=/home/xianyang/.t005-mamba-home/libxcrypt-prefix
root=/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter
msgpack="$root/artifacts/t005/msgpack_attempt/source/include"
log="$root/artifacts/t005/msgpack_attempt"
export PATH="$base/bin:$PATH"
export CMAKE_PREFIX_PATH="$ompl:$base"
export CPATH="$msgpack:$crypt/include${CPATH:+:$CPATH}"
export LIBRARY_PATH="$crypt/lib${LIBRARY_PATH:+:$LIBRARY_PATH}"
export LD_LIBRARY_PATH="$ompl/lib:$base/lib:$crypt/lib:${LD_LIBRARY_PATH:-}"
{
  printf 'CPATH=%s\n' "$CPATH"
  printf 'LIBRARY_PATH=%s\n' "$LIBRARY_PATH"
  printf 'LD_LIBRARY_PATH=%s\n' "$LD_LIBRARY_PATH"
  find "$crypt" -name crypt.h -print
} >"$log/libxcrypt_build_environment.txt"
cmake --build "$root/artifacts/t005/msgpack_attempt/db_cbs_build" --parallel 2 >"$log/db_cbs_resume_stdout.log" 2>"$log/db_cbs_resume_stderr.log"
rc=$?
printf '%s\n' "$rc" >"$log/db_cbs_resume_exit_code.txt"
exit "$rc"
