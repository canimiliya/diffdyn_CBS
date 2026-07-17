#!/usr/bin/env bash
set -euo pipefail

PREFIX=/home/xianyang/.t005-mamba-home/env-crocoddyl
"$PREFIX/bin/python" --version
"$PREFIX/bin/cmake" --version
"$PREFIX/bin/x86_64-conda-linux-gnu-c++" --version
"$PREFIX/bin/python" -c "import crocoddyl, pinocchio; print(crocoddyl.__file__); print(getattr(crocoddyl, '__version__', 'unknown')); print(pinocchio.__version__)"
find "$PREFIX" \( -iname 'crocoddylConfig.cmake' -o -iname 'CrocoddylConfig.cmake' -o -iname 'crocoddyl-config.cmake' \) -print
find "$PREFIX" \( -iname 'pinocchioConfig.cmake' -o -iname 'PinocchioConfig.cmake' \) -print
