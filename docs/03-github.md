# 3 · GitHub: estructura y Secrets

## Repositorio

- `https://github.com/NANDI-Services/nandios-repo`, **público** (Actions sin costo
  y PKGBUILDs auditables por cualquiera).
- Pertenece a la organización **NANDI-Services** (cuenta de GitHub de la
  empresa), igual que `nandios-iso`. Se transfirieron desde la cuenta personal
  `Rettercorp`, que sigue con permiso de escritura. Los Secrets viajaron con
  los repos; GitHub redirige las URLs viejas, pero todo el código y la
  documentación ya usan `NANDI-Services/...`.
- Rama principal: `main`. Todo push a `main` que toque `packages/`,
  `scripts/`, `keys/` o el workflow **publica**.

```
.
├── .gitattributes                # fuerza LF: los checksums de PKGBUILD dependen de eso
├── .gitignore                    # nunca commitear paquetes, DBs ni claves
├── .github/workflows/build.yml   # jobs build + verify
├── packages/
│   └── <pkgbase>/
│       ├── PKGBUILD
│       └── (archivos locales: .desktop, scripts, parches, .install)
├── scripts/build-repo.sh         # toda la lógica de build/publicación
├── keys/nandios.asc              # clave pública (también se sube a R2)
└── docs/
```

## Secrets de Actions

*Settings → Secrets and variables → Actions → Repository secrets*

| Secret | Contenido | De dónde sale |
|---|---|---|
| `R2_ACCOUNT_ID` | ID de la cuenta Cloudflare (32 hex) | Panel R2, columna derecha |
| `R2_ACCESS_KEY_ID` | Access Key ID S3 del token de R2 | [Token de CI](02-cloudflare-r2.md#3-token-para-github-actions-s3) |
| `R2_SECRET_ACCESS_KEY` | Secret Access Key S3 | ídem |
| `GPG_PRIVATE_KEY` | Clave privada armored, sin passphrase | [Seguridad](07-seguridad.md) |

Los valores no fijos van como `env:` al principio del workflow:

```yaml
env:
  REPO_NAME: nandios
  R2_BUCKET: nandios-repo
  REPO_URL: https://repo.rettercorp.com
```

### ⚠️ Cargar Secrets sin romperlos

Un salto de línea o un `\r` de más dentro de un Secret rompe la autenticación
(R2 responde `403`) o la importación de la clave GPG
(`no valid OpenPGP data found`). En Windows, **no** uses un pipe de
PowerShell 5.1 hacia `gh`. Usá:

```bash
# valores de una línea
gh secret set R2_ACCESS_KEY_ID -R NANDI-Services/nandios-repo --body "$VALOR"
# archivos (clave GPG): redirección desde bash
gh secret set GPG_PRIVATE_KEY -R NANDI-Services/nandios-repo < nandios-signing-PRIVATE.asc
```

## Pull requests

Los PRs ejecutan el build completo **sin publicar** (`PUBLISH=0`): no usan las
credenciales de R2, y los PRs desde forks ni siquiera reciben Secrets. Los
paquetes resultantes quedan 7 días como *artifact* del workflow para
probarlos (`pacman -U`).

## Recomendado (pendiente)

- **Branch protection** en `main`: exigir PR y que el check `build` pase. Así
  nadie publica un paquete sin revisión.
- **Environment `production`** con los Secrets de R2 y GPG, y aprobación
  manual si en algún momento se suman colaboradores externos.
