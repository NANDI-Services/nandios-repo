# NandiOS package repository

Precompiled packages (`.pkg.tar.zst`) for NandiOS, an Arch-based distribution.
Users never compile anything: GitHub Actions builds every package here and
publishes a signed pacman repository.

```
packages/<name>/PKGBUILD  ──push──▶  GitHub Actions (archlinux container)
                                       makepkg + repo-add (signed)
                                              │ rclone
                                              ▼
                                   Cloudflare R2  bucket "nandios-repo"
                                              │ custom domain
                                              ▼
                              https://repo.rettercorp.com/x86_64/
```

## Use the repository

```bash
# 1. Trust the NandiOS signing key
curl -fsSLO https://repo.rettercorp.com/nandios.asc
sudo pacman-key --add nandios.asc
sudo pacman-key --lsign-key B62712DF251946895F7A5617504E424481698866

# 2. Add to /etc/pacman.conf (after [extra])
[nandios]
SigLevel = Required
Server = https://repo.rettercorp.com/$arch

# 3. Check
sudo pacman -Sy
pacman -Sl nandios          # lists the packages in the repo
sudo pacman -S nandios-hello && nandios-hello
```

## Add a package

1. Create `packages/<name>/PKGBUILD` (plus any local source files).
2. Push to `main`. The workflow builds only packages whose exact
   `name-version-release` file is not published yet, adds them to the DB,
   signs everything and uploads it.
3. **To ship an update, bump `pkgver` or `pkgrel`.** A published file is never
   overwritten (clients cache it by name).
4. Delete the folder to remove the package from the repo; its files are pruned
   from R2 on the next run.

Pull requests build everything but publish nothing (the packages are kept as a
workflow artifact for 7 days).

## Layout

| Path | Purpose |
|---|---|
| `packages/` | One folder per package, each with a `PKGBUILD` |
| `scripts/build-repo.sh` | Build, `repo-add`, upload, prune (runs in CI) |
| `.github/workflows/build.yml` | `build` job + `verify` job (installs from the live repo) |
| `keys/nandios.asc` | Public signing key, also served at `/nandios.asc` |

## Infrastructure

**Cloudflare R2**
- Bucket: `nandios-repo` (no public `r2.dev` URL)
- Custom domain: `repo.rettercorp.com` → serves the bucket publicly
- CI token: account API token limited to *Workers R2 Storage Bucket Item
  Read + Write* on bucket `nandios-repo` only. Its S3 credentials are
  `Access Key ID = token id`, `Secret = sha256(token value)`.

**GitHub Actions secrets**

| Secret | Value |
|---|---|
| `R2_ACCOUNT_ID` | Cloudflare account ID |
| `R2_ACCESS_KEY_ID` | S3 access key of the bucket-scoped R2 token |
| `R2_SECRET_ACCESS_KEY` | S3 secret of that token |
| `GPG_PRIVATE_KEY` | Armored private key `B627…8866` (no passphrase) |

The DB files are uploaded with `Cache-Control: no-cache`; package files are
immutable and cached for a year.
