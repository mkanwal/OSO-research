#!/usr/bin/env bash
# Deletes backup branches whose work is already in main, so they do not pile up (firm
# decision 2026-11-13). Run by .github/workflows/tidy-backups.yml after every push to main;
# cloud sessions cannot delete branches themselves.
#
#   bash scripts/tidy-backups.sh            # delete merged backup/* branches
#   bash scripts/tidy-backups.sh --dry-run  # only list what would be deleted
#
# A branch is deleted only when its tip commit is already in main, so no work is lost. The
# delete is pinned to the commit that was checked (--force-with-lease): if an agent pushed to
# the branch in between, the delete is refused and the branch stays. Only refs under backup/
# are ever touched. TIDY_REMOTE and TIDY_BASE override origin and main (used by the test).
set -euo pipefail

remote="${TIDY_REMOTE:-origin}"
base="${TIDY_BASE:-main}"
dry=0
[ "${1:-}" = "--dry-run" ] && dry=1

git fetch -q --prune "$remote" \
  "+refs/heads/$base:refs/remotes/$remote/$base" \
  "+refs/heads/backup/*:refs/remotes/$remote/backup/*"

deleted=0 kept=0 refused=0
while IFS= read -r ref; do
  [ -n "$ref" ] || continue
  branch="${ref#refs/remotes/$remote/}"
  sha="$(git rev-parse "$ref")"
  if git merge-base --is-ancestor "$sha" "refs/remotes/$remote/$base"; then
    if [ "$dry" = 1 ]; then
      echo "would delete $branch (${sha:0:7}, already in $base)"
      deleted=$((deleted + 1))
    elif git push -q --force-with-lease="refs/heads/$branch:$sha" "$remote" ":refs/heads/$branch" 2>/dev/null; then
      echo "deleted $branch (${sha:0:7}, already in $base)"
      deleted=$((deleted + 1))
    else
      echo "kept $branch: it changed while tidying (delete refused)"
      refused=$((refused + 1))
    fi
  else
    echo "kept $branch: has work not yet in $base"
    kept=$((kept + 1))
  fi
done < <(git for-each-ref --format='%(refname)' "refs/remotes/$remote/backup/")

echo "summary: ${deleted} deleted$([ "$dry" = 1 ] && echo ' (dry run)'), ${kept} kept with unmerged work, ${refused} refused"
