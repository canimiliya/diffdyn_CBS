#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TP="$ROOT/third_party"
mkdir -p "$TP"

clone_if_missing() {
  local url="$1"
  local dir="$2"
  if [ -d "$TP/$dir/.git" ]; then
    echo "[skip] $dir already exists"
  else
    git clone "$url" "$TP/$dir"
  fi
}

clone_if_missing https://github.com/Jiaoyang-Li/EECBS.git EECBS
clone_if_missing https://github.com/IMRCLab/db-CBS.git db-CBS
clone_if_missing https://github.com/IMRCLab/db-lacam.git db-lacam
clone_if_missing https://github.com/lis-epfl/apg_trajectory_tracking.git apg_trajectory_tracking
clone_if_missing https://github.com/IMRCLab/Kinodynamic-Conflict-Based-Search.git Kinodynamic-Conflict-Based-Search
clone_if_missing https://github.com/Kei18/mapf-visualizer.git mapf-visualizer

OUT="$TP/THIRD_PARTY_COMMITS.txt"
: > "$OUT"
for d in "$TP"/*; do
  if [ -d "$d/.git" ]; then
    name="$(basename "$d")"
    sha="$(git -C "$d" rev-parse HEAD)"
    branch="$(git -C "$d" branch --show-current || true)"
    printf '%s\t%s\t%s\n' "$name" "$sha" "$branch" | tee -a "$OUT"
  fi
done

echo "Third-party commits written to $OUT"
echo "Next: inspect every LICENSE and record it in docs/02_OPEN_SOURCE_REUSE_MAP.md."
