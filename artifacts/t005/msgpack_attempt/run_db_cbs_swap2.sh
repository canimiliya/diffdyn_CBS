#!/usr/bin/env bash
set -u

ROOT=/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter
BASE_PREFIX=/home/xianyang/.t005-mamba-home/env-crocoddyl
OMPL_PREFIX=/home/xianyang/.t005-mamba-home/ompl-1.6-prefix
LIBXCRYPT_PREFIX=/home/xianyang/.t005-mamba-home/libxcrypt-prefix
IPOPT_PREFIX=/home/xianyang/.t005-mamba-home/ipopt-prefix
BUILD_DIR="$ROOT/artifacts/t005/msgpack_attempt/db_cbs_build"
EVIDENCE_DIR="$ROOT/artifacts/t005/msgpack_attempt"
RESULT_DIR="$ROOT/artifacts/reproduction/kinodynamic/result_files"

export LD_LIBRARY_PATH="$BUILD_DIR/k_cbs/Kinodynamic-Conflict-Based-Search/lib:$OMPL_PREFIX/lib:$BASE_PREFIX/lib:$LIBXCRYPT_PREFIX/lib:$IPOPT_PREFIX/lib"

cd "$BUILD_DIR"
timeout 600 ./db_cbs \
  -i "$ROOT/third_party/db-CBS/example/swap2_demo.yaml" \
  -o "$RESULT_DIR/result_dbcbs.yaml" \
  --joint "$RESULT_DIR/dbcbs_joint.yaml" \
  --optimization "$RESULT_DIR/result_dbcbs_opt.yaml" \
  -c "$EVIDENCE_DIR/cfg.yaml" \
  >"$EVIDENCE_DIR/db_cbs_run_stdout.log" \
  2>"$EVIDENCE_DIR/db_cbs_run_stderr.log"
exit_code=$?
printf '%s\n' "$exit_code" >"$EVIDENCE_DIR/db_cbs_run_exit_code.txt"
exit "$exit_code"
