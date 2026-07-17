#!/usr/bin/env bash
set -u
build_dir="/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter/artifacts/t005/crocoddyl_attempt/db_cbs_eigen_compat_build"
log_dir="/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter/artifacts/t005/crocoddyl_attempt"
cmake --build "$build_dir" --parallel 2 >"$log_dir/db_cbs_resume_build_stdout.log" 2>"$log_dir/db_cbs_resume_build_stderr.log"
printf '%s\n' "$?" >"$log_dir/db_cbs_resume_build_exit_code.txt"
