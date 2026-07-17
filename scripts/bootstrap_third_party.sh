#!/usr/bin/env bash
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TP="$ROOT/third_party"
mkdir -p "$TP"

clone_if_missing() {
  local url="$1"
  local dir="$2"
  local path="$TP/$dir"
  local attempt
  local status_output

  if [ -d "$path/.git" ]; then
    if ! status_output="$(git -c core.autocrlf=true -C "$path" status --porcelain --ignore-submodules=all 2>&1)"; then
      echo "[error] cannot inspect $dir worktree: $status_output" >&2
      return 1
    fi
    if [ -n "$status_output" ]; then
      echo "[error] $dir has local changes; refusing to update" >&2
      return 1
    fi
    if ! git -C "$path" submodule foreach --quiet --recursive \
      'test -z "$(git -c core.autocrlf=true status --porcelain --ignore-submodules=all)"'; then
      echo "[error] $dir has local changes inside an initialized submodule" >&2
      return 1
    fi
    echo "[skip] $dir already exists and is clean"
  elif [ -e "$path" ]; then
    echo "[error] $path exists but is not a Git repository" >&2
    return 1
  else
    for attempt in 1 2; do
      echo "[clone] $dir attempt $attempt/2"
      if git clone --depth 1 "$url" "$path"; then
        break
      fi
      if [ "$attempt" -eq 2 ] || [ -e "$path" ]; then
        echo "[error] failed to clone $dir without a safe retry" >&2
        return 1
      fi
    done
  fi

  if [ "$(git -C "$path" remote get-url origin)" != "$url" ]; then
    echo "[error] $dir origin does not match $url" >&2
    return 1
  fi

  if [ -f "$path/.gitmodules" ]; then
    for attempt in 1 2; do
      echo "[submodule] $dir attempt $attempt/2"
      if git \
        -c url.https://github.com/.insteadOf=git@github.com: \
        -c url.https://github.com/.insteadOf=ssh://git@github.com/ \
        -C "$path" submodule update --init --recursive --depth 1; then
        break
      fi
      if [ "$attempt" -eq 2 ]; then
        echo "[error] failed to initialize submodules for $dir" >&2
        return 1
      fi
    done
  fi
}

failures=0
clone_if_missing https://github.com/Jiaoyang-Li/EECBS.git EECBS || failures=$((failures + 1))
clone_if_missing https://github.com/IMRCLab/db-CBS.git db-CBS || failures=$((failures + 1))
clone_if_missing https://github.com/IMRCLab/db-lacam.git db-lacam || failures=$((failures + 1))
clone_if_missing https://github.com/lis-epfl/apg_trajectory_tracking.git apg_trajectory_tracking || failures=$((failures + 1))
clone_if_missing https://github.com/IMRCLab/Kinodynamic-Conflict-Based-Search.git Kinodynamic-Conflict-Based-Search || failures=$((failures + 1))
clone_if_missing https://github.com/Kei18/mapf-visualizer.git mapf-visualizer || failures=$((failures + 1))

OUT="$TP/THIRD_PARTY_COMMITS.txt"
OUT_TMP="$OUT.tmp.$$"
printf 'name\tcommit\tbranch\ttag\torigin\n' > "$OUT_TMP"
for d in "$TP"/*; do
  if [ -d "$d/.git" ]; then
    name="$(basename "$d")"
    sha="$(git -C "$d" rev-parse HEAD)"
    branch="$(git -C "$d" branch --show-current || true)"
    tag="$(git -C "$d" describe --tags --exact-match 2>/dev/null || true)"
    origin="$(git -C "$d" remote get-url origin)"
    printf '%s\t%s\t%s\t%s\t%s\n' "$name" "$sha" "$branch" "$tag" "$origin" | tee -a "$OUT_TMP"
  fi
done
mv "$OUT_TMP" "$OUT"

echo "Third-party commits written to $OUT"
echo "Next: inspect every LICENSE and record it in docs/02_OPEN_SOURCE_REUSE_MAP.md."

if [ "$failures" -ne 0 ]; then
  echo "[error] $failures repositories failed" >&2
  exit 1
fi
