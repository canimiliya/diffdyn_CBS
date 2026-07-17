#!/usr/bin/env bash
set -u
source_dir=/home/xianyang/.t005-sources/ompl-1.6
log_dir=/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter/artifacts/t005/ompl_source_attempt
git -c http.proxy=http://127.0.0.1:7890 -c https.proxy=http://127.0.0.1:7890 \
  ls-remote --tags https://github.com/ompl/ompl.git refs/tags/1.6.0 refs/tags/1.6.0^{} \
  >"$log_dir/tag_query_stdout.log" 2>"$log_dir/tag_query_stderr.log"
git -c http.proxy=http://127.0.0.1:7890 -c https.proxy=http://127.0.0.1:7890 \
  clone --branch 1.6.0 --depth 1 https://github.com/ompl/ompl.git "$source_dir" \
  >"$log_dir/clone_stdout.log" 2>"$log_dir/clone_stderr.log"
git -C "$source_dir" rev-parse HEAD >"$log_dir/source_commit.txt"
git -C "$source_dir" submodule update --init --recursive \
  >>"$log_dir/clone_stdout.log" 2>>"$log_dir/clone_stderr.log"
