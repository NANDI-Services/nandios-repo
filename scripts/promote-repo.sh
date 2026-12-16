#!/usr/bin/env bash
# NandiOS repo, step 3 of 3: after verify passed, copy the signed packages and
# DB to the public repo. Packages first, DB last, then prune.
#
# Usage: promote-repo.sh SIGNED.TAR
# Environment: RCLONE_CONFIG_R2_*, R2_BUCKET, REPO_NAME
set -euo pipefail

INPUT="${1:?usage: promote-repo.sh signed.tar}"
REPO_NAME="${REPO_NAME:-nandios}"
R2_BUCKET="${R2_BUCKET:-nandios-repo}"
ARCH="x86_64"
WORKSPACE="$(pwd)"
WORK="${WORK:-/build}"
PUB="$WORK/promote"
REMOTE="r2:$R2_BUCKET/$ARCH"

log() { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
db_field() { bsdtar -xOf "$1" '*/desc' 2>/dev/null | awk -v f="%$2%" '$0==f{getline; print}'; }

rm -rf "$PUB"; mkdir -p "$PUB"
tar -C "$PUB" --no-same-owner -xf "$INPUT"

log "Uploading packages"
rclone copy "$PUB/pkgs" "$REMOTE" --header-upload 'Cache-Control: public, max-age=31536000, immutable' -v
log "Uploading database"
rclone copy "$PUB/db" "$REMOTE" --header-upload 'Cache-Control: no-cache, max-age=0' -v

log "Pruning files no longer referenced by the DB"
KEEP=$(db_field "$PUB/db/$REPO_NAME.db.tar.gz" FILENAME)
[[ -n "$KEEP" ]] || { echo "empty DB: nothing is pruned"; exit 1; }
rclone lsf --files-only "$REMOTE" | { grep -E '\.pkg\.tar\.zst(\.sig)?$|\.old(\.sig)?$' || true; } | while read -r f; do
  grep -qxF "${f%.sig}" <<<"$KEEP" || { echo "  - $f"; rclone deletefile "$REMOTE/$f"; }
done

rclone copyto "$WORKSPACE/keys/$REPO_NAME.asc" "r2:$R2_BUCKET/$REPO_NAME.asc" --header-upload 'Cache-Control: no-cache, max-age=0'

log "Publishing source code of copyleft packages"
# never overwrite what is already there
[[ -z "$(ls -A "$PUB/sources" 2>/dev/null)" ]] || rclone copy "$PUB/sources" "r2:$R2_BUCKET/sources" --ignore-existing -v

rclone delete "r2:$R2_BUCKET/staging" 2>/dev/null || true
