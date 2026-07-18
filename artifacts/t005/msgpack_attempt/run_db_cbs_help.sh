#!/usr/bin/env bash
set -u

BASE_PREFIX=/home/xianyang/.t005-mamba-home/env-crocoddyl
OMPL_PREFIX=/home/xianyang/.t005-mamba-home/ompl-1.6-prefix
LIBXCRYPT_PREFIX=/home/xianyang/.t005-mamba-home/libxcrypt-prefix
IPOPT_PREFIX=/home/xianyang/.t005-mamba-home/ipopt-prefix
BUILD_DIR=/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter/artifacts/t005/msgpack_attempt/db_cbs_build
EVIDENCE_DIR=/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter/artifacts/t005/msgpack_attempt

export LD_LIBRARY_PATH="$BUILD_DIR/k_cbs/Kinodynamic-Conflict-Based-Search/lib:$OMPL_PREFIX/lib:$BASE_PREFIX/lib:$LIBXCRYPT_PREFIX/lib:$IPOPT_PREFIX/lib"

cd "$BUILD_DIR"
./db_cbs --help >"$EVIDENCE_DIR/db_cbs_help_stdout.log" 2>"$EVIDENCE_DIR/db_cbs_help_stderr.log"
exit_code=$?
printf '%s\n' "$exit_code" >"$EVIDENCE_DIR/db_cbs_help_exit_code.txt"
exit "$exit_code"
