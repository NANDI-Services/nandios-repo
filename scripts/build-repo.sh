#!/usr/bin/env bash
# NandiOS package repository builder.
#
# Runs inside an archlinux container (GitHub Actions). It:
#   1. lists what is already published in R2 and fetches the current DB,
#   2. orders packages/*/ by their dependencies on each other (tsort),
#   3. builds only packages whose exact file is not published yet; each one is
#      added to the DB right away, so the next build can depend on it,
#   4. drops from the DB packages whose folder was deleted from packages/,
#   5. uploads packages first, database last, then prunes stale files.
#
# Environment:
#   PUBLISH=1            talk to R2 (otherwise: build everything, no upload)
#   REPO_NAME            pacman repo name            (default: nandios)
#   REPO_URL             public base URL             (default: https://repo.rettercorp.com)
#   R2_BUCKET            bucket name                 (default: nandios-repo)
#   GPG_PRIVATE_KEY      armored secret key; required when PUBLISH=1
#   RCLONE_CONFIG_R2_*   rclone remote "r2" (set by the workflow)
set -euo pipefail

REPO_NAME="${REPO_NAME:-nandios}"
REPO_URL="${REPO_URL:-https://repo.rettercorp.com}"
R2_BUCKET="${R2_BUCKET:-nandios-repo}"
ARCH="x86_64"
PUBLISH="${PUBLISH:-0}"
WORKSPACE="$(pwd)"
WORK="/build"
REPO_DIR="$WORK/repo"          # PKGDEST + DB: also served to pacman as file://
REMOTE="r2:${R2_BUCKET}/${ARCH}"
DB="$REPO_DIR/$REPO_NAME.db.tar.gz"
PUBKEY="$WORKSPACE/keys/$REPO_NAME.asc"

log()  { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m  -> %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31mERROR: %s\033[0m\n' "$*"; exit 1; }
asb()  { sudo -u builder -H "$@"; }   # run as the unprivileged build user

# Values of a field (NAME, FILENAME...) for every package in a pacman DB.
db_field() {
  [[ -f "$1" ]] || return 0
  bsdtar -xOf "$1" '*/desc' 2>/dev/null | awk -v f="%$2%" '$0==f{getline; print}'
}

# ------------------------------------------------------------ sanity checks
if [[ -f "$WORKSPACE/packages/$REPO_NAME-keyring/$REPO_NAME-pubkey" ]]; then
  cmp -s "$PUBKEY" "$WORKSPACE/packages/$REPO_NAME-keyring/$REPO_NAME-pubkey" \
    || die "keys/$REPO_NAME.asc and packages/$REPO_NAME-keyring/$REPO_NAME-pubkey differ"
fi
if [[ "$PUBLISH" == 1 && -z "${GPG_PRIVATE_KEY:-}" ]]; then
  die "PUBLISH=1 needs GPG_PRIVATE_KEY: the repo only serves signed packages"
fi

# ---------------------------------------------------------------- setup
log "Preparing build environment"
# multilib, like NandiOS itself: Steam and the 32-bit libraries (nandios-gaming)
if ! grep -q '^\[multilib\]' /etc/pacman.conf; then
  printf '\n[multilib]\nInclude = /etc/pacman.d/mirrorlist\n' >> /etc/pacman.conf
fi
pacman -Syu --noconfirm --needed base-devel git rclone sudo python python-yaml >/dev/null
id builder &>/dev/null || useradd -m builder
echo 'builder ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/builder
rm -rf "$WORK"; mkdir -p "$WORK/src" "$REPO_DIR"
cp -r "$WORKSPACE/packages/." "$WORK/src/"

mkdir -p /etc/makepkg.conf.d
cat > /etc/makepkg.conf.d/nandios.conf <<EOF
PKGDEST=$REPO_DIR
PACKAGER="NandiOS Build Bot <repo@rettercorp.com>"
MAKEFLAGS="-j$(nproc)"
OPTIONS=(strip docs !libtool !staticlibs emptydirs zipman purge !debug lto)
EOF

# pacman in this container trusts the repo key, so dependencies coming from
# [nandios] are verified like on a user's machine.
pacman-key --init &>/dev/null || true
pacman-key --add "$PUBKEY" >/dev/null
pacman-key --lsign-key "$(gpg --show-keys --with-colons "$PUBKEY" | awk -F: '/^fpr/{print $10; exit}')" >/dev/null

SIGN=""
if [[ -n "${GPG_PRIVATE_KEY:-}" ]]; then
  log "Importing signing key"
  printf '%s\n' "$GPG_PRIVATE_KEY" | asb gpg --batch --import 2>&1 | grep -v '^gpg: key' || true
  KEYID=$(asb gpg --batch --with-colons --list-secret-keys | awk -F: '/^fpr/{print $10; exit}')
  [[ -n "$KEYID" ]] || die "could not import GPG key"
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
    if grep -qxF "$f" <<<"$REMOTE_FILES"; then rclone copyto "$REMOTE/$f" "$REPO_DIR/$f"; fi
  done
else
  # Pull requests: start from the public DB (+ signatures) so dependencies on
  # already published packages resolve. Nothing is uploaded.
  log "Fetching public DB (read-only)"
  for f in "$REPO_NAME".db.tar.gz{,.sig} "$REPO_NAME".files.tar.gz{,.sig}; do
    curl -fsSL "$REPO_URL/$ARCH/$f" -o "$REPO_DIR/$f" 2>/dev/null || rm -f "$REPO_DIR/$f"
  done
fi
for f in db files; do
  [[ -f "$REPO_DIR/$REPO_NAME.$f.tar.gz" ]] && ln -sf "$REPO_NAME.$f.tar.gz" "$REPO_DIR/$REPO_NAME.$f"
  [[ -f "$REPO_DIR/$REPO_NAME.$f.tar.gz.sig" ]] && ln -sf "$REPO_NAME.$f.tar.gz.sig" "$REPO_DIR/$REPO_NAME.$f.sig"
done
chown -R builder:builder "$WORK"

# [nandios] for this container: local dir first (fresh builds), public repo as
# fallback (published packages whose files are not downloaded).
LOCAL_REPO_ON=0
SIGLEVEL="PackageOptional DatabaseNever"   # unsigned PR builds: local DB has no .sig
[[ -n "$SIGN" ]] && SIGLEVEL="Required"
refresh_local_repo() {
  [[ -f "$DB" ]] || return 0
  if [[ "$LOCAL_REPO_ON" != 1 ]]; then
    cat >> /etc/pacman.conf <<EOF

[$REPO_NAME]
SigLevel = $SIGLEVEL
Server = file://$REPO_DIR
Server = $REPO_URL/\$arch
EOF
    LOCAL_REPO_ON=1
  fi
  pacman -Sy --noconfirm >/dev/null
}
refresh_local_repo

# ------------------------------------------------------------ build order
log "Resolving build order"
declare -A OWNER=()   # pkgname -> package folder
mapfile -t PKGDIRS < <(find "$WORK/src" -mindepth 2 -maxdepth 2 -name PKGBUILD -printf '%h\n' | sort)
for dir in "${PKGDIRS[@]}"; do
  (cd "$dir" && asb makepkg --printsrcinfo > .SRCINFO) || die "invalid PKGBUILD in $(basename "$dir")"
  while read -r n; do OWNER[$n]=$(basename "$dir"); done < <(awk '$1=="pkgname"{print $3}' "$dir/.SRCINFO")
done

# Every package the catalog says comes from [nandios] must be built here.
CATALOG="$WORKSPACE/catalog/nandios-apps.yaml"
if [[ -f "$CATALOG" ]]; then
  missing_cat=()
  while read -r p; do
    [[ -n "${OWNER[$p]:-}" ]] || missing_cat+=("$p")
  done < <(grep -oE '(paquete|nombre): *[A-Za-z0-9@._+-]+, *origen: *nandios' "$CATALOG" | sed -E 's/^[a-z]+: *([^,]+),.*/\1/')
  (( ${#missing_cat[@]} == 0 )) || die "catalog lists packages not in packages/: ${missing_cat[*]}"
  echo "  catalog OK"

  # The installer's step-by-step pages are generated from the catalog: current?
  if [[ -d "$WORKSPACE/packages/nandios-calamares" ]]; then
    python3 "$WORKSPACE/scripts/catalog-installer.py" --check "$CATALOG" "$WORKSPACE/packages/nandios-calamares" \
      || die "installer pages out of date: run scripts/catalog-installer.py --images, then bump nandios-calamares"
    echo "  installer pages OK"
  fi
fi

# Edited a file next to a PKGBUILD but not its checksum? Say so now, by name,
# instead of after minutes of dependency installs.
python3 "$WORKSPACE/scripts/check-local-sums.py" \
  || die "stale checksums (listed above): run 'python scripts/check-local-sums.py --fix' and commit"

edges() {
  for dir in "${PKGDIRS[@]}"; do
    local base; base=$(basename "$dir")
    echo "$base $base"
    awk '$1 ~ /^(make|check)?depends(_x86_64)?$/ {print $3}' "$dir/.SRCINFO" | sed 's/[<>=].*//' |
      while read -r dep; do
        owner="${OWNER[$dep]:-}"
        if [[ -n "$owner" && "$owner" != "$base" ]]; then echo "$owner $base"; fi
      done
  done
}
ORDER=$(edges | tsort) || die "dependency cycle between packages (see tsort output above)"
echo "  $(tr '\n' ' ' <<<"$ORDER")"

# ----------------------------------------------------------------- build
BUILT=(); FAILED=()
for name in $ORDER; do
  dir="$WORK/src/$name"
  cd "$dir"
  mapfile -t files < <(asb makepkg --packagelist)

  missing=0
  for f in "${files[@]}"; do grep -qxF "$(basename "$f")" <<<"$REMOTE_FILES" || missing=1; done
  if (( ! missing )); then echo "  = $name: already published, skipping"; continue; fi

  log "Building $name"
  if asb makepkg --syncdeps --noconfirm --clean --cleanbuild ${SIGN:+--sign}; then
    asb repo-add -q ${SIGN:+--sign --verify} "$DB" "${files[@]}"
    BUILT+=("${files[@]}")
    refresh_local_repo
  else
    FAILED+=("$name"); warn "$name FAILED"
  fi
done
cd "$WORK"

# -------------------------------------------------------------- database
CHANGED=0
if (( ${#BUILT[@]} )); then CHANGED=1; fi

# Packages whose folder no longer exists in packages/ (only if nothing failed,
# so a broken PKGBUILD never removes a working package from the repo).
if (( ! ${#FAILED[@]} )); then
  mapfile -t STALE < <(comm -23 <(db_field "$DB" NAME | sort -u) <(printf '%s\n' "${!OWNER[@]}" | sort -u))
  if (( ${#STALE[@]} )); then
    log "Removing from DB: ${STALE[*]}"
    asb repo-remove -q ${SIGN:+--sign --verify} "$DB" "${STALE[@]}"
    CHANGED=1
  fi
fi

# pacman reads $REPO_NAME.db; repo-add makes it a symlink, which object
# storage cannot hold, so upload real copies.
for l in "$REPO_NAME".db "$REPO_NAME".files "$REPO_NAME".db.sig "$REPO_NAME".files.sig; do
  if [[ -L "$REPO_DIR/$l" ]]; then cp --remove-destination "$(readlink -f "$REPO_DIR/$l")" "$REPO_DIR/$l"; fi
done

# ---------------------------------------------------------------- upload
if [[ "$PUBLISH" == 1 && "$CHANGED" == 1 ]]; then
  log "Uploading packages"
  rclone copy "$REPO_DIR" "$REMOTE" --include '*.pkg.tar.zst' --include '*.pkg.tar.zst.sig' \
    --header-upload 'Cache-Control: public, max-age=31536000, immutable' -v
  log "Uploading database"
  rclone copy "$REPO_DIR" "$REMOTE" \
    --filter '- *.old' --filter '- *.old.sig' \
    --filter "+ $REPO_NAME.db*" --filter "+ $REPO_NAME.files*" --filter '- *' \
    --header-upload 'Cache-Control: no-cache, max-age=0' -v

  log "Pruning files no longer referenced by the DB"
  KEEP=$(db_field "$DB" FILENAME)
  { grep -E '\.pkg\.tar\.zst(\.sig)?$' <<<"$REMOTE_FILES" || true; } | while read -r f; do
    base="${f%.sig}"
    grep -qxF "$base" <<<"$KEEP" || { echo "  - $f"; rclone deletefile "$REMOTE/$f"; }
  done
  # repo-add's backups (*.old, *.old.sig) are never published.
  { grep -E '\.old(\.sig)?$' <<<"$REMOTE_FILES" || true; } | while read -r f; do
    echo "  - $f"; rclone deletefile "$REMOTE/$f"
  done
fi

if [[ "$PUBLISH" == 1 ]]; then
  rclone copyto "$PUBKEY" "r2:$R2_BUCKET/$REPO_NAME.asc" --header-upload 'Cache-Control: no-cache, max-age=0'
  # fleet update policy (NANDI can pause automatic updates on every PC)
  if [[ -f "$WORKSPACE/policy/updates.txt" ]]; then
    rclone copyto "$WORKSPACE/policy/updates.txt" "r2:$R2_BUCKET/policy/updates.txt"       --header-upload 'Cache-Control: no-cache, max-age=0' --header-upload 'Content-Type: text/plain; charset=utf-8'
  fi

  # Copyleft (GPL/AGPL) programs we redistribute: the exact source code of each
  # published version, next to the repo (https://repo.rettercorp.com/sources/).
  # A PKGBUILD says where it is with _sourcecode=. See docs/28-distribucion.md.
  log "Publishing source code of copyleft packages"
  SOURCES=$(rclone lsf --files-only "r2:$R2_BUCKET/sources" 2>/dev/null || true)
  for dir in "$WORK"/src/*/; do
    info=$(cd "$dir" && bash -c 'source ./PKGBUILD >/dev/null 2>&1; [ -n "${_sourcecode:-}" ] && printf "%s %s %s\n" "${pkgbase:-$pkgname}" "$pkgver-$pkgrel" "$_sourcecode"') || continue
    [[ -n "$info" ]] || continue
    read -r pname pver purl <<<"$info"
    ext=$(sed -E 's/.*(\.tar\.[a-z0-9]+|\.zip)$/\1/' <<<"$purl")
    [[ "$ext" == "$purl" ]] && ext=.tar.gz
    file="${pname%-bin}-$pver-source$ext"
    if ! grep -qxF "$file" <<<"$SOURCES"; then
      echo "  + $file"
      if curl -fsSL --retry 3 -o "$WORK/$file" "$purl"; then
        rclone copyto "$WORK/$file" "r2:$R2_BUCKET/sources/$file"
        rm -f "$WORK/$file"
      else
        warn "could not download the source of $pname ($purl)"
      fi
    fi
    # Our own changes (*.patch next to the PKGBUILD) go with the source.
    for patchfile in "$dir"*.patch; do
      [[ -f "$patchfile" ]] || continue
      pfile="${pname%-bin}-$pver-$(basename "$patchfile")"
      grep -qxF "$pfile" <<<"$SOURCES" || { echo "  + $pfile"; rclone copyto "$patchfile" "r2:$R2_BUCKET/sources/$pfile"; }
    done
  done
fi

log "Repository contents"
db_field "$DB" FILENAME | sed 's/^/  /'

if (( ${#FAILED[@]} )); then
  echo; warn "Failed packages: ${FAILED[*]}"; exit 1
fi
