#!/bin/bash
# Exits when a child's remote branch head or a report file changes, so a background run wakes the coordinator.
# Usage: watch-children.sh <workspace> <branch glob> <report folder> <repo> [<repo> ...]
set -u
if [ $# -lt 4 ]; then
  echo "usage: $0 <workspace> <branch glob> <report folder> <repo> [<repo> ...]" >&2
  exit 2
fi
workspace=$1; glob=$2; reports=$3; shift 3
repos=("$@")
minutes=${WATCH_MINUTES:-40}

snap() {
  for r in "${repos[@]}"; do
    git -C "$workspace/$r" ls-remote --heads origin "$glob" 2>/dev/null
  done
  # Reports only: screenshots and logs in the same folder change too often to wake on.
  ls -l "$reports"/*.md 2>/dev/null
}

base=$(snap)
i=0
while [ "$i" -lt "$minutes" ]; do
  i=$((i + 1))
  sleep 60
  now=$(snap)
  if [ "$now" != "$base" ]; then
    echo "CHANGED after ${i} min:"
    diff <(echo "$base") <(echo "$now")
    exit 0
  fi
done
echo "No change in ${minutes} min"
