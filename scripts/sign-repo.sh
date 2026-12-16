#!/usr/bin/env bash
# NandiOS repo, step 2 of 3: check what build-repo.sh produced, sign it and put
# it in staging/ for the verify job. It has the signing key, so it never runs
# anything from the packages: their content is only read.
#
# Usage: sign-repo.sh OUT.TAR
# Environment: GPG_PRIVATE_KEY, RCLONE_CONFIG_R2_*, R2_BUCKET, REPO_NAME
set -euo pipefail

INPUT="${1:?usage: sign-repo.sh out.tar}"
REPO_NAME="${REPO_NAME:-nandios}"
R2_BUCKET="${R2_BUCKET:-nandios-repo}"
ARCH="x86_64"
WORKSPACE="$(pwd)"
WORK="${WORK:-/build}"
IN="$WORK/in"
REPO_DIR="$WORK/repo"
PUB="$WORK/publish"            # what promote-repo.sh will upload
REMOTE="r2:$R2_BUCKET/$ARCH"
STAGING="r2:$R2_BUCKET/staging"
DB="$REPO_DIR/$REPO_NAME.db.tar.gz"
NOCACHE='Cache-Control: no-store'

log()  { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m  -> %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31mERROR: %s\033[0m\n' "$*"; exit 1; }
db_field() {
  [[ -f "$1" ]] || return 0
  bsdtar -xOf "$1" '*/desc' 2>/dev/null | awk -v f="%$2%" '$0==f{getline; print}'
}

[[ -n "${GPG_PRIVATE_KEY:-}" ]] || die "GPG_PRIVATE_KEY is required"
rm -rf "$IN" "$REPO_DIR" "$PUB"
mkdir -p "$IN" "$REPO_DIR" "$PUB/pkgs" "$PUB/db" "$PUB/sources"

export GNUPGHOME="$WORK/gnupg"
rm -rf "$GNUPGHOME"; mkdir -m 700 "$GNUPGHOME"
printf '%s\n' "$GPG_PRIVATE_KEY" | gpg --batch --quiet --import
KEYID=$(gpg --batch --with-colons --list-secret-keys | awk -F: '/^fpr/{print $10; exit}')
[[ -n "$KEYID" ]] || die "could not import GPG key"
sign() { gpg --batch --yes --quiet --local-user "$KEYID" --detach-sign --no-armor --output "$1.sig" "$1"; }

log "Unpacking the build output"
tar -C "$IN" --no-same-owner --no-same-permissions -xf "$INPUT"
[[ -z "$(find "$IN" ! -type f ! -type d)" ]] || die "links or special files in the build output"

log "Reading the published DB"
# listing the root never fails on an empty bucket: an error here is real
REMOTE_FILES=$(rclone lsf --files-only -R "r2:$R2_BUCKET")
for f in "$REPO_NAME".db.tar.gz{,.sig} "$REPO_NAME".files.tar.gz{,.sig}; do
  if grep -qxF "$ARCH/$f" <<<"$REMOTE_FILES"; then rclone copyto "$REMOTE/$f" "$REPO_DIR/$f"; fi
done
[[ ! -f "$DB" ]] || gpg --batch --quiet --verify "$DB.sig" "$DB" 2>/dev/null || die "the published DB has a bad signature"
PUBLISHED=$(db_field "$DB" FILENAME)

# Third-party programs may not bring anything that runs as root on its own,
# except what is listed here.
allowed_system_file() {
  case "$1:$2" in
    rustdesk-bin:usr/lib/systemd/system/rustdesk.service) return 0 ;;
    calamares:usr/share/polkit-1/actions/io.calamares.calamares.policy) return 0 ;;
  esac
  return 1
}

check_package() {  # file
  local f=$1 base info name ver arch path
  base=$(basename "$f")
  info=$(bsdtar -xOqf "$f" .PKGINFO) || die "$base: no .PKGINFO"
  name=$(sed -n 's/^pkgname = //p' <<<"$info" | head -1)
  ver=$(sed -n 's/^pkgver = //p' <<<"$info" | head -1)
  arch=$(sed -n 's/^arch = //p' <<<"$info" | head -1)
  # never a name that could replace an Arch package
  [[ -f "$WORKSPACE/packages/$name/PKGBUILD" || "$name" =~ ^(nandios|nandi|plymouth-theme-nandi)- ]] \
    || die "$base: unexpected package name '$name'"
  [[ "$base" == "$name-$ver-$arch.pkg.tar.zst" ]] || die "$base: file name does not match its content"
  # an install scriptlet runs as root: only the one that is in git
  if bsdtar -tf "$f" | grep -qx '.INSTALL'; then
    local found=0 s
    for s in "$WORKSPACE"/packages/*/*.install; do
      cmp -s <(bsdtar -xOqf "$f" .INSTALL) "$s" && found=1
    done
    (( found )) || die "$base: install script that is not in the repository"
  fi
  [[ "$name" =~ ^(nandios|nandi|plymouth-theme-nandi)- ]] && return 0
  if bsdtar -tvf "$f" | awk '$1 ~ /^-/ && $1 ~ /[sS]/' | grep -q .; then die "$base: setuid/setgid file"; fi
  while read -r path; do
    allowed_system_file "$name" "$path" || die "$base: unexpected system file $path"
  done < <(bsdtar -tf "$f" | grep -E '^(etc|usr/lib/systemd|usr/lib/udev|usr/share/polkit-1|usr/share/libalpm|usr/share/dbus-1/(system|system-services))/.*[^/]$' || true)
}

log "Checking and signing new packages"
NEW=()
shopt -s nullglob
for f in "$IN"/pkgs/*.pkg.tar.zst; do
  base=$(basename "$f")
  if grep -qxF "$base" <<<"$PUBLISHED"; then warn "$base already published: ignored"; continue; fi
  check_package "$f"
  cp "$f" "$REPO_DIR/$base"
  sign "$REPO_DIR/$base"
  NEW+=("$REPO_DIR/$base")
  echo "  + $base"
done
if (( ${#NEW[@]} )); then
  repo-add -q --sign --key "$KEYID" --verify "$DB" "${NEW[@]}"
  for f in "${NEW[@]}"; do cp "$f" "$f.sig" "$PUB/pkgs/"; done
fi

# Packages whose folder no longer exists (never if something failed to build)
if [[ ! -e "$IN/failed.txt" ]]; then
  mapfile -t STALE < <(comm -23 <(db_field "$DB" NAME | sort -u) <(sort -u "$IN/pkgnames.txt"))
  if (( ${#STALE[@]} )); then
    (( ${#STALE[@]} <= 5 )) || die "refusing to drop ${#STALE[@]} packages at once: ${STALE[*]}"
    log "Removing from DB: ${STALE[*]}"
    repo-remove -q --sign --key "$KEYID" --verify "$DB" "${STALE[@]}"
  fi
fi

# repo-add's symlinks become real files (object storage has no links)
for kind in db files; do
  [[ -f "$REPO_DIR/$REPO_NAME.$kind.tar.gz" ]] || continue
  for suffix in "" .sig; do
    cp "$REPO_DIR/$REPO_NAME.$kind.tar.gz$suffix" "$PUB/db/$REPO_NAME.$kind.tar.gz$suffix"
    cp "$REPO_DIR/$REPO_NAME.$kind.tar.gz$suffix" "$PUB/db/$REPO_NAME.$kind$suffix"
  done
done

for f in "$IN"/sources/*; do
  [[ "$(basename "$f")" =~ ^[A-Za-z0-9][A-Za-z0-9._+:-]*-source[A-Za-z0-9._-]*$|\.patch$ ]] || die "unexpected source file $(basename "$f")"
  cp "$f" "$PUB/sources/"
done

log "Uploading to staging"
rclone delete "$STAGING" 2>/dev/null || true
# staging holds the whole repo, so verify never needs the public one: with two
# servers pacman resumes a download on top of the first one's "404" page.
# Unchanged packages are copied inside the storage, without downloading them.
( cd "$PUB/pkgs" && ls ) > "$WORK/new-files"
db_field "$DB" FILENAME | while read -r f; do printf '%s\n%s.sig\n' "$f" "$f"; done \
  | { grep -vxFf "$WORK/new-files" || true; } > "$WORK/kept-files"
[[ ! -s "$WORK/kept-files" ]] || rclone copy "$REMOTE" "$STAGING/$ARCH" --files-from "$WORK/kept-files"
rclone copy "$PUB/pkgs" "$STAGING/$ARCH" --header-upload "$NOCACHE"
rclone copy "$PUB/db" "$STAGING/$ARCH" --header-upload "$NOCACHE"

# Fleet update policy (NANDI can pause automatic updates on every PC). Here and
# not after the checks: a pause must go out even if a build is broken.
if [[ -f "$WORKSPACE/policy/updates.txt" ]]; then
  log "Publishing the update policy"
  cp "$WORKSPACE/policy/updates.txt" "$WORK/updates.txt"
  sign "$WORK/updates.txt"
  for f in updates.txt.sig updates.txt; do
    rclone copyto "$WORK/$f" "r2:$R2_BUCKET/policy/$f" --header-upload 'Cache-Control: no-cache, max-age=0'
  done
fi

tar -C "$PUB" -cf "$WORK/signed.tar" .
rm -rf "$GNUPGHOME"
