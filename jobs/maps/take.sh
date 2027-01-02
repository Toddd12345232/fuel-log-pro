#!/bin/bash
# Puts new lists online, when they're good enough to replace the old ones:   take.sh <folder with new lists> <"" or big> <what it is> <list> [<list> ...]
# Each one is compared with the one people have (guard.py). One that looks wrong stays back and the job ends with an error, so GitHub sends an e-mail; the others go on.
set -uo pipefail
new="$1"; big="$2"; what="$3"; shift 3; here="$(cd "$(dirname "$0")" && pwd)"; late=""
for id in "$@"; do
  echo "== $id"; out=$(python3 -I "$here/regions/guard.py" "data/$id.json" "$new/$id.json" $big); ok=$?; echo "$out"
  { echo "### $id"; echo '```'; echo "$out"; echo '```'; } >> "${GITHUB_STEP_SUMMARY:-/dev/null}"
  if [ $ok != 0 ]; then late="$late $id"; elif ! grep -qx same <<< "$out"; then cp "$new/$id.json" "data/$id.json"; fi
done
set -e
python3 -I "$here/regions/packs.py" data
git config user.name "github-actions[bot]"; git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
mkdir -p jobs/maps/read; date -u +%F > "jobs/maps/read/${1%%-*}.txt"   # the day it was last read, also when nothing had changed (late.py)
git add data jobs/maps/regions/raw jobs/maps/read
if git diff --cached --quiet; then echo "nothing new"
else
  git commit -q -m "$what"; git pull -q --rebase; git push -q
  gh api -X POST "repos/$GITHUB_REPOSITORY/pages/builds" --jq .status
  for i in $(seq 1 30); do
    sleep 15
    if curl -sf "https://${GITHUB_REPOSITORY_OWNER,,}.github.io/${GITHUB_REPOSITORY#*/}/data/index.json?$GITHUB_RUN_ID-$i" | cmp -s - data/index.json; then echo "live"; break; fi
    if [ "$i" = 30 ]; then echo "the page still has the old lists"; exit 1; fi
  done
fi
if [ -n "$late" ]; then echo "kept back, somebody has to look:$late"; exit 1; fi
