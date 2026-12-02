#!/usr/bin/env bash
# Bumps packages/* to their latest upstream version.
#
# Runs in an archlinux container (.github/workflows/update.yml):
#   1. nvchecker reads updates/nvchecker.toml and finds the upstream versions,
#   2. for each package where upstream is newer: pkgver=<new>, pkgrel=1, and
#      updpkgsums downloads the new sources and writes their checksums,
#   3. one commit per package is pushed to the current branch (main when
#      scheduled); on main the build workflow is then dispatched (pushes made
#      with GITHUB_TOKEN do not trigger workflows).
#
# Environment: GITHUB_TOKEN (nvchecker API quota, push, workflow dispatch)
#              DRY_RUN=1 to only report what would change.
set -euo pipefail

WORKSPACE="$(pwd)"
CONFIG="$WORKSPACE/updates/nvchecker.toml"
DRY_RUN="${DRY_RUN:-0}"

log()  { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m  -> %s\033[0m\n' "$*"; }
asb()  { sudo -u builder -H "$@"; }

log "Preparing"
pacman -Syu --noconfirm --needed git nvchecker pacman-contrib github-cli sudo python >/dev/null
id builder &>/dev/null || useradd -m builder
echo 'builder ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/builder
git config --global --add safe.directory "$WORKSPACE"
git config --global user.name  "NandiOS Update Bot"
git config --global user.email "repo@rettercorp.com"
chown -R builder:builder "$WORKSPACE"

mkdir -p /tmp/nvchecker
printf '[keys]\ngithub = "%s"\n' "${GITHUB_TOKEN:-}" > /tmp/nvchecker/keys.toml
chmod 600 /tmp/nvchecker/keys.toml
echo '{"version": 2, "data": {}}' > /tmp/nvchecker/old.json

log "Checking upstream versions"
nvchecker -c "$CONFIG" -k /tmp/nvchecker/keys.toml --logger json >/tmp/nvchecker/log.json 2>&1 || true
# Report errors (a broken source must not block the others).
python - <<'EOF'
import json
for line in open('/tmp/nvchecker/log.json'):
    try: e = json.loads(line)
    except ValueError: continue
    if e.get('level') in ('error', 'warning', 'exception'):
        print(f"  !! {e.get('name', '?')}: {e.get('event', '')} {e.get('error', '')}")
EOF
mapfile -t NEW < <(python -c '
import json
d = json.load(open("/tmp/nvchecker/new.json")).get("data", {})
for name, v in sorted(d.items()):
    print(name, v["version"])
')

UPDATED=()
for line in "${NEW[@]}"; do
  read -r name newver <<<"$line"
  pkgbuild="$WORKSPACE/packages/$name/PKGBUILD"
  [[ -f "$pkgbuild" ]] || { warn "$name: no packages/$name/PKGBUILD"; continue; }

  # Upstream text goes into a PKGBUILD: accept only a valid pkgver.
  if [[ ! "$newver" =~ ^[0-9][0-9A-Za-z._+]*$ ]]; then
    warn "$name: refusing suspicious version '$newver'"; continue
  fi
  curver=$(cd "$(dirname "$pkgbuild")" && asb bash -c 'source ./PKGBUILD >/dev/null 2>&1; echo "$pkgver"')
  if (( $(vercmp "$newver" "$curver") <= 0 )); then
    printf '  = %-28s %s\n' "$name" "$curver"; continue
  fi
  printf '  ↑ %-28s %s -> %s\n' "$name" "$curver" "$newver"
  [[ "$DRY_RUN" == 1 ]] && continue

  cd "$(dirname "$pkgbuild")"
  sed -i -E "s/^pkgver=.*/pkgver=$newver/; s/^pkgrel=.*/pkgrel=1/" PKGBUILD
  if ! asb updpkgsums >/tmp/nvchecker/$name.log 2>&1; then
    warn "$name: could not fetch new sources, skipping"; tail -5 /tmp/nvchecker/$name.log
    git checkout -- PKGBUILD; cd "$WORKSPACE"; continue
  fi
  if ! asb makepkg --printsrcinfo >/dev/null; then
    warn "$name: PKGBUILD broken after bump, skipping"; git checkout -- PKGBUILD; cd "$WORKSPACE"; continue
  fi
  rm -rf src pkg ./*.deb ./*.zip ./*.tar.* ./*.pacman ./*.pkg.tar.zst ./*.rpm 2>/dev/null || true
  git add PKGBUILD
  git commit -q -m "$name: $curver -> $newver" -m "Automatic update (nvchecker)."
  UPDATED+=("$name $newver")
  cd "$WORKSPACE"
done

if (( ${#UPDATED[@]} == 0 )); then
  log "Everything is up to date"; exit 0
fi

log "Publishing ${#UPDATED[@]} update(s)"
printf '  %s\n' "${UPDATED[@]}"
BRANCH="${GITHUB_REF_NAME:-main}"
git push origin "HEAD:$BRANCH"
# Publishing only happens from main; other branches are for testing the updater.
if [[ "$BRANCH" == main ]]; then
  gh workflow run build.yml --ref main
else
  warn "branch $BRANCH: pushed, build not dispatched (only main publishes)"
fi
