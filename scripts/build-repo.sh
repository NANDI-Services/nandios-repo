#!/usr/bin/env bash
# NandiOS package repository builder: step 1 of 3, WITHOUT any secret.
#
# Runs inside an archlinux container (GitHub Actions). Compiling runs other
# people's code (calamares, uxplay), so this step has no signing key and no
# storage credentials; sign-repo.sh and promote-repo.sh do the rest. It:
#   1. reads the public DB to know what is already published,
#   2. orders packages/*/ by their dependencies on each other (tsort),
#   3. builds only packages whose exact file is not published yet,
#   4. downloads the source code of copyleft packages still missing,
#   5. leaves everything in /build/out.tar for the signing step.
#
# Environment:
#   REPO_NAME            pacman repo name            (default: nandios)
#   REPO_URL             public base URL             (default: https://repo.rettercorp.com)
set -euo pipefail

REPO_NAME="${REPO_NAME:-nandios}"
REPO_URL="${REPO_URL:-https://repo.rettercorp.com}"
ARCH="x86_64"
WORKSPACE="$(pwd)"
WORK="/build"
REPO_DIR="$WORK/repo"          # PKGDEST + DB: also served to pacman as file://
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
# ---------------------------------------------------------------- setup
log "Preparing build environment"
# multilib, like NandiOS itself: Steam and the 32-bit libraries (nandios-gaming)
if ! grep -q '^\[multilib\]' /etc/pacman.conf; then
  printf '\n[multilib]\nInclude = /etc/pacman.d/mirrorlist\n' >> /etc/pacman.conf
fi
pacman -Syu --noconfirm --needed base-devel git sudo python python-yaml >/dev/null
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

# ---------------------------------------------------------- remote state
# Aborting on errors matters: an empty answer would rebuild every package and
# publish different files under the same names.
log "Fetching the published DB (read-only)"
for f in "$REPO_NAME".db.tar.gz "$REPO_NAME".files.tar.gz; do
  code=$(curl -sS --retry 3 -o "$REPO_DIR/$f" -w '%{http_code}' "$REPO_URL/$ARCH/$f") || die "cannot reach $REPO_URL"
  case "$code" in
    200) ;;
    404) rm -f "$REPO_DIR/$f" ;;
    *) die "HTTP $code fetching $f" ;;
  esac
done
REMOTE_FILES=$(db_field "$DB" FILENAME)
echo "  $(grep -c . <<<"$REMOTE_FILES" || true) packages published"
for f in db files; do
  [[ -f "$REPO_DIR/$REPO_NAME.$f.tar.gz" ]] && ln -sf "$REPO_NAME.$f.tar.gz" "$REPO_DIR/$REPO_NAME.$f"
  [[ -f "$REPO_DIR/$REPO_NAME.$f.tar.gz.sig" ]] && ln -sf "$REPO_NAME.$f.tar.gz.sig" "$REPO_DIR/$REPO_NAME.$f.sig"
done
chown -R builder:builder "$WORK"

# [nandios] for this container: local dir first (fresh builds), public repo as
# fallback (published packages whose files are not downloaded).
LOCAL_REPO_ON=0
SIGLEVEL="PackageOptional DatabaseNever"   # local DB is unsigned here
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
  # A package built in this run exists only on disk. After a few "not on disk"
  # errors pacman stops using the file:// server, so put them in its cache.
  cp "$REPO_DIR"/*.pkg.tar.zst /var/cache/pacman/pkg/ 2>/dev/null || true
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
  if asb makepkg --syncdeps --noconfirm --clean --cleanbuild; then
    asb repo-add -q "$DB" "${files[@]}"
    BUILT+=("${files[@]}")
    refresh_local_repo
  else
    FAILED+=("$name"); warn "$name FAILED"
  fi
done
cd "$WORK"

# --------------------------------------------------------------- output
OUT="$WORK/out"
mkdir -p "$OUT/pkgs" "$OUT/sources"
for f in "${BUILT[@]}"; do cp "$f" "$OUT/pkgs/"; done
printf '%s\n' "${!OWNER[@]}" | sort -u > "$OUT/pkgnames.txt"
# the signing step never drops a package from the repo if something failed
(( ${#FAILED[@]} )) && printf '%s\n' "${FAILED[@]}" > "$OUT/failed.txt"

# Copyleft (GPL/AGPL) programs we redistribute: the exact source code of each
# published version, next to the repo (https://repo.rettercorp.com/sources/).
# A PKGBUILD says where it is with _sourcecode=, plus _sourcecode_extra=(
# "name|url" ) for git submodules. See docs/28-distribucion.md.
log "Fetching source code of copyleft packages"
published() { curl -sfI --retry 3 -o /dev/null "$REPO_URL/sources/$1"; }
fetch_source() {  # file url
  published "$1" && return 0
  echo "  + $1"
  curl -fsSL --retry 3 -o "$OUT/sources/$1" "$2" || { rm -f "$OUT/sources/$1"; FAILED+=("source:$1"); warn "could not download $2"; }
}
for dir in "$WORK"/src/*/; do
  info=$(cd "$dir" && asb bash -c 'source ./PKGBUILD >/dev/null 2>&1; [ -n "${_sourcecode:-}" ] && { printf "%s %s %s\n" "${pkgbase:-$pkgname}" "$pkgver-$pkgrel" "$_sourcecode"; for x in "${_sourcecode_extra[@]}"; do echo "$x"; done; }') || continue
  [[ -n "$info" ]] || continue
  read -r pname pver purl <<<"$(head -1 <<<"$info")"
  prefix="${pname%-bin}-$pver"
  ext=$(sed -E 's/.*(\.tar\.[a-z0-9]+|\.zip)$/\1/' <<<"$purl")
  [[ "$ext" == "$purl" ]] && ext=.tar.gz
  fetch_source "$prefix-source$ext" "$purl"
  while IFS='|' read -r xname xurl; do
    [[ -n "$xurl" ]] && fetch_source "$prefix-source-$xname.tar.gz" "$xurl"
  done < <(tail -n +2 <<<"$info")
  # Our own changes (*.patch next to the PKGBUILD) go with the source.
  for patchfile in "$dir"*.patch; do
    [[ -f "$patchfile" ]] || continue
    pfile="$prefix-$(basename "$patchfile")"
    published "$pfile" || cp "$patchfile" "$OUT/sources/$pfile"
  done
done

tar -C "$OUT" -cf "$WORK/out.tar" .
[[ -n "${GITHUB_OUTPUT:-}" ]] && echo "ready=1" >> "$GITHUB_OUTPUT"

log "Built"
printf '  %s\n' "${BUILT[@]##*/}"

if (( ${#FAILED[@]} )); then
  echo; warn "Failed: ${FAILED[*]}"; exit 1
fi
