#!/usr/bin/env bash
# Back up an agent's work in progress to GitHub so a machine restart or the end of a cloud
# session cannot lose it. Run from inside the agent's worktree after each commit:
#
#   bash scripts/backup-branch.sh <task-slug>   # e.g. youtube-popups, privacy-page
#
# Plain descriptive names only (firm decision 2026-11-11): task numbers such as abc-096 are refused.
# Pushes HEAD to `backup/<name>`. One branch per task, named after the task (firm decision
# 2026-11-13; .claude/firm/FIRM.md "Keeping work safe" item 2). Overwriting is safe: the script reads the branch's current commit on
# GitHub first and pushes with --force-with-lease against exactly that commit (or against
# "absent"), so a push by another agent in between is refused, never overwritten. Network
# errors are retried. Branch deletion is refused from cloud sessions; after every push to main
# the "Tidy backup branches" workflow deletes merged backups (scripts/tidy-backups.sh).
# Uncommitted changes are not backed up: commit first.
#
# BACKUP_REMOTE overrides the remote (default origin); used by the script's own test.
set -euo pipefail

name="${1:?usage: backup-branch.sh <task-slug>}"
case "$name" in
  *[!a-z0-9._-]*) echo "name may contain only a-z 0-9 . _ -" >&2; exit 1 ;;
esac
if printf '%s' "$name" | grep -Eq '(^|[-._])[a-z]{1,6}-?[0-9]+([-._]|$)'; then
  echo "use a plain descriptive name for your task, not a task number (e.g. privacy-page)" >&2
  exit 1
fi
remote="${BACKUP_REMOTE:-origin}"
ref="refs/heads/backup/$name"

if [ -n "$(git status --porcelain)" ]; then
  echo "note: uncommitted changes are not included in the backup; commit them first" >&2
fi

delay=2
for attempt in 1 2 3 4 5; do
  if [ "$attempt" -gt 1 ]; then
    echo "retrying in ${delay}s" >&2
    sleep "$delay"
    delay=$((delay * 2))
  fi
  # Current commit of the backup branch on the remote ("" when it does not exist yet).
  if ! listing="$(git ls-remote --heads "$remote" "$ref" 2>&1)"; then
    echo "could not read $ref from $remote: $listing" >&2
    continue
  fi
  expected="$(printf '%s\n' "$listing" | awk -v r="$ref" '$2 == r { print $1 }')"
  if out="$(git push --force-with-lease="$ref:$expected" "$remote" "HEAD:$ref" 2>&1)"; then
    printf '%s\n' "$out"
    echo "backed up $(git rev-parse --short HEAD) to backup/$name"
    exit 0
  fi
  printf '%s\n' "$out" >&2
  if printf '%s' "$out" | grep -q 'stale info'; then
    echo "backup/$name changed on $remote while backing up: another agent is using it." >&2
    echo "Nothing was overwritten. Each task needs its own branch:" >&2
    echo "  bash scripts/backup-branch.sh <task-slug>   (e.g. youtube-popups)" >&2
    exit 2
  fi
done
echo "backup push failed after retries" >&2
exit 1
