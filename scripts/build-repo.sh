#!/usr/bin/env bash
# NandiOS package repository builder.
#
# Runs inside an archlinux container (GitHub Actions). It:
#   1. lists what is already published in R2,
#   2. builds only the packages in packages/*/ whose exact file is not published yet,
#   3. updates (and signs) the pacman database with repo-add,
#   4. drops from the DB packages whose folder was deleted from packages/,
#   5. uploads packages first, database last, then prunes stale files.
#
# Environment:
#   PUBLISH=1            talk to R2 (otherwise: build everything locally, no upload)
#   REPO_NAME            pacman repo name            (default: nandios)
#   R2_BUCKET            bucket name                 (default: nandios-repo)
#   GPG_PRIVATE_KEY      armored secret key; if set, packages and DB get signed
#   RCLONE_CONFIG_R2_*   rclone remote "r2" (set by the workflow)
set -euo pipefail

REPO_NAME="${REPO_NAME:-nandios}"
R2_BUCKET="${R2_BUCKET:-nandios-repo}"
ARCH="x86_64"
PUBLISH="${PUBLISH:-0}"
WORKSPACE="$(pwd)"
WORK="/build"
REMOTE="r2:${R2_BUCKET}/${ARCH}"
DB="$WORK/repo/$REPO_NAME.db.tar.gz"

log()  { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m  -> %s\033[0m\n' "$*"; }
asb()  { sudo -u builder -H "$@"; }   # run as the unprivileged build user

# Names of packages contained in a pacman DB (one per line).
db_field() { # $1=db file  $2=FIELD (NAME|FILENAME)
  [[ -f "$1" ]] || return 0
  bsdtar -xOf "$1" '*/desc' 2>/dev/null | awk -v f="%$2%" '$0==f{getline; print}'
}

# ---------------------------------------------------------------- setup
log "Preparing build environment"
pacman -Syu --noconfirm --needed base-devel git rclone sudo >/dev/null
id builder &>/dev/null || useradd -m builder
echo 'builder ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/builder
rm -rf "$WORK"; mkdir -p "$WORK"/{src,out,repo}
cp -r "$WORKSPACE/packages/." "$WORK/src/"

mkdir -p /etc/makepkg.conf.d
cat > /etc/makepkg.conf.d/nandios.conf <<EOF
PKGDEST=$WORK/out
PACKAGER="NandiOS Build Bot <repo@rettercorp.com>"
MAKEFLAGS="-j$(nproc)"
OPTIONS=(strip docs !libtool !staticlibs emptydirs zipman purge !debug lto)
EOF

SIGN=""
if [[ -n "${GPG_PRIVATE_KEY:-}" ]]; then
  log "Importing signing key"
  printf '%s\n' "$GPG_PRIVATE_KEY" | asb gpg --batch --import 2>&1 | grep -v '^gpg: key' || true
  KEYID=$(asb gpg --batch --with-colons --list-secret-keys | awk -F: '/^fpr/{print $10; exit}')
  [[ -n "$KEYID" ]] || { echo "Could not import GPG key"; exit 1; }
  echo "GPGKEY=$KEYID" >> /etc/makepkg.conf.d/nandios.conf
  SIGN=1
  echo "  signing with $KEYID"
else
  warn "GPG_PRIVATE_KEY not set: packages and database will NOT be signed"
fi

# ---------------------------------------------------------- remote state
REMOTE_FILES=""
if [[ "$PUBLISH" == 1 ]]; then
  log "Reading published state from R2 ($R2_BUCKET)"
  # Listing the bucket root never fails on an empty bucket, so an error here
  # is a real auth/network error and we abort instead of rebuilding a DB from
  # scratch (which would drop every published package).
  REMOTE_FILES=$(rclone lsf --files-only -R "r2:$R2_BUCKET" | sed -n "s|^$ARCH/||p")
  echo "  $(grep -c . <<<"$REMOTE_FILES" || true) files published"
  for f in "$REPO_NAME".db.tar.gz{,.sig} "$REPO_NAME".files.tar.gz{,.sig}; do
    if grep -qxF "$f" <<<"$REMOTE_FILES"; then rclone copyto "$REMOTE/$f" "$WORK/repo/$f"; fi
  done
fi
chown -R builder:builder "$WORK"

# ----------------------------------------------------------------- build
BUILT=(); FAILED=(); WANTED_NAMES=()
mapfile -t PKGDIRS < <(find "$WORK/src" -mindepth 2 -maxdepth 2 -name PKGBUILD -printf '%h\n' | sort)

for dir in "${PKGDIRS[@]}"; do
  name=$(basename "$dir")
  cd "$dir"
  mapfile -t names < <(asb makepkg --printsrcinfo | awk '$1=="pkgname"{print $3}')
  WANTED_NAMES+=("${names[@]}")
  mapfile -t files < <(asb makepkg --packagelist)

  missing=0
  for f in "${files[@]}"; do grep -qxF "$(basename "$f")" <<<"$REMOTE_FILES" || missing=1; done
  if (( ! missing )); then echo "  = $name: already published, skipping"; continue; fi

  log "Building $name"
  if asb makepkg --syncdeps --noconfirm --clean --cleanbuild ${SIGN:+--sign}; then
    BUILT+=("${files[@]}")
  else
    FAILED+=("$name"); warn "$name FAILED"
  fi
done
cd "$WORK"

# -------------------------------------------------------------- database
CHANGED=0
if (( ${#BUILT[@]} )); then
  log "Adding ${#BUILT[@]} package(s) to $REPO_NAME"
  asb repo-add ${SIGN:+--sign --verify} "$DB" "${BUILT[@]}"
  CHANGED=1
fi

# Packages whose folder no longer exists in packages/ (only if nothing failed,
# so a broken PKGBUILD never removes a working package from the repo).
if (( ! ${#FAILED[@]} )); then
  mapfile -t STALE < <(comm -23 <(db_field "$DB" NAME | sort -u) <(printf '%s\n' "${WANTED_NAMES[@]}" | sort -u))
  if (( ${#STALE[@]} )); then
    log "Removing from DB: ${STALE[*]}"
    asb repo-remove ${SIGN:+--sign --verify} "$DB" "${STALE[@]}"
    CHANGED=1
  fi
fi

# pacman reads $REPO_NAME.db; repo-add makes it a symlink, which object
# storage cannot hold, so replace symlinks with real copies.
for l in "$REPO_NAME".db "$REPO_NAME".files "$REPO_NAME".db.sig "$REPO_NAME".files.sig; do
  [[ -L "$WORK/repo/$l" ]] && cp --remove-destination "$(readlink -f "$WORK/repo/$l")" "$WORK/repo/$l"
done

# ---------------------------------------------------------------- upload
if [[ "$PUBLISH" == 1 && "$CHANGED" == 1 ]]; then
  log "Uploading packages"
  rclone copy "$WORK/out" "$REMOTE" --include '*.pkg.tar.zst' --include '*.pkg.tar.zst.sig' \
    --header-upload 'Cache-Control: public, max-age=31536000, immutable' -v
  log "Uploading database"
  rclone copy "$WORK/repo" "$REMOTE" --exclude '*.old' \
    --header-upload 'Cache-Control: no-cache, max-age=0' -v

  log "Pruning files no longer referenced by the DB"
  KEEP=$(db_field "$DB" FILENAME)
  { grep -E '\.pkg\.tar\.zst(\.sig)?$' <<<"$REMOTE_FILES" || true; } | while read -r f; do
    base="${f%.sig}"
    grep -qxF "$base" <<<"$KEEP" || { echo "  - $f"; rclone deletefile "$REMOTE/$f"; }
  done
fi

if [[ "$PUBLISH" == 1 && -f "$WORKSPACE/keys/$REPO_NAME.asc" ]]; then
  rclone copyto "$WORKSPACE/keys/$REPO_NAME.asc" "r2:$R2_BUCKET/$REPO_NAME.asc" \
    --header-upload 'Cache-Control: no-cache, max-age=0'
fi

log "Repository contents"
db_field "$DB" FILENAME | sed 's/^/  /'

if (( ${#FAILED[@]} )); then
  echo; warn "Failed packages: ${FAILED[*]}"; exit 1
fi
