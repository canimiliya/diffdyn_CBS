#!/usr/bin/env bash
set -u

ROOT=/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter
BUILD="$ROOT/artifacts/t005/msgpack_attempt/db_cbs_build"
OUT="$ROOT/artifacts/t005/runtime_diagnosis/db_cbs_swap2_double_integrator"
BASE=/home/xianyang/.t005-mamba-home/env-crocoddyl
OMPL=/home/xianyang/.t005-mamba-home/ompl-1.6-prefix
CRYPT=/home/xianyang/.t005-mamba-home/libxcrypt-prefix
IPOPT=/home/xianyang/.t005-mamba-home/ipopt-prefix

export LD_LIBRARY_PATH="$BUILD/k_cbs/Kinodynamic-Conflict-Based-Search/lib:$OMPL/lib:$BASE/lib:$CRYPT/lib:$IPOPT/lib"
cd "$BUILD"
./dynoplan/dynobench/check_trajectory_multirobot \
  --result_file "$OUT/result_dbcbs_opt.yaml" \
  --env_file "$ROOT/third_party/db-CBS/example/swap2_double_integrator.yaml" \
  --models_base_path ../dynoplan/dynobench/models/ \
  --goal_tol 999999 \
  >"$OUT/checker_stdout.log" \
  2>"$OUT/checker_stderr.log"
exit_code=$?
printf '%s\n' "$exit_code" >"$OUT/checker_exit_code.txt"
exit "$exit_code"
