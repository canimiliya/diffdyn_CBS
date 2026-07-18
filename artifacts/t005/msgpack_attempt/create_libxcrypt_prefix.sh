#!/usr/bin/env bash
set -u
root=/mnt/d/Desktop/diffdyn_cbs/diffdyn_cbs_mvp_starter
micromamba="$root/artifacts/t005/linux_attempt/micromamba/micromamba"
prefix=/home/xianyang/.t005-mamba-home/libxcrypt-prefix
log="$root/artifacts/t005/msgpack_attempt"
"$micromamba" create -y -p "$prefix" -c conda-forge --strict-channel-priority libxcrypt=4.4.36 >"$log/libxcrypt_create_stdout.log" 2>"$log/libxcrypt_create_stderr.log"
rc=$?
printf '%s\n' "$rc" >"$log/libxcrypt_create_exit_code.txt"
if [ "$rc" -eq 0 ]; then
  "$micromamba" list -p "$prefix" >"$log/libxcrypt_package_list.txt"
fi
exit "$rc"
