# 7 · Seguridad y claves

## Modelo de confianza

```
Usuario confía en ── clave GPG B627…8866 ── firma ──▶ nandios.db + cada .pkg.tar.zst
                                                       (se valida aunque la CDN o R2 se vean comprometidos)
```

HTTPS protege el transporte. **La firma GPG protege el contenido**: aunque
alguien lograra escribir en el bucket, pacman rechazaría cualquier paquete o
DB que no esté firmado con la clave privada.

## Clave de firma

| Dato | Valor |
|---|---|
| UID | `NandiOS Repository Signing Key <repo@rettercorp.com>` |
| Algoritmo | Ed25519, solo firma |
| Huella | `B62712DF251946895F7A5617504E424481698866` |
| Vencimiento | ninguno |
| Pública | `keys/nandios.asc` y `https://repo.rettercorp.com/nandios.asc` |
| Distribución | Paquete `nandios-keyring` (`/usr/share/pacman/keyrings/nandios{.gpg,-trusted,-revoked}`) |
| Privada | Secret `GPG_PRIVATE_KEY` + backup en el NAS de casa (ver abajo) |
| Revocación | certificado generado al crear la clave (en el backup) |

### Backup (obligatorio)

La privada, el keyring GPG y el certificado de revocación se generaron en la
máquina del mantenedor, **fuera del repositorio**, y tienen copia en el NAS de
casa (dataset `Backups_NandiOS`, solo accesible por el administrador).
Restaurar: `gpg --import nandios-signing-PRIVATE.asc`.

Si se pierde la privada no se pueden firmar más paquetes: habría que rotar la
clave y que todas las PCs confíen en la nueva.

### Rotación de la clave

1. Generar la nueva (`gpg --quick-gen-key "..." ed25519 sign 0`).
2. En `packages/nandios-keyring/`: agregar la clave nueva a `nandios-pubkey`
   (las dos claves en el mismo archivo), su huella a `nandios-trusted` y
   `pkgver` = fecha. Copiar ese archivo a `keys/nandios.asc`. Publicar (todavía
   firma la vieja).
3. Esperar a que las PCs actualicen.
4. Cambiar `GPG_PRIVATE_KEY` por la nueva.
5. Nueva versión de `nandios-keyring` sin la vieja. Si estuvo comprometida,
   su huella va a `nandios-revoked`.

## Token de R2

- Limitado a *Object Read & Write* sobre el bucket `nandios-repo`. No puede
  tocar DNS, otros buckets ni la configuración de la cuenta.
- **Rotación:** crear un token nuevo (ver [R2](02-cloudflare-r2.md)), actualizar
  los dos Secrets y borrar el viejo en *Manage API Tokens*.
- Si se filtra: borrarlo de inmediato. Como mucho alguien podría borrar o
  sobrescribir objetos, pero **no** podría firmar paquetes válidos (pacman los
  rechazaría). Se recupera relanzando el workflow, que vuelve a publicar lo
  que falte.

## Token maestro de Cloudflare

El token amplio que se usó para crear la infraestructura **no** está en
GitHub ni en el repo. Tiene que vivir fuera de cualquier carpeta versionada.
Conviene darle vencimiento o revocarlo cuando no se use.

## Riesgos de la cadena de suministro

- Los `PKGBUILD` corren en CI con `sudo` (para instalar dependencias). Un
  PKGBUILD malicioso podría robar la clave GPG del runner. **Revisá cada
  PKGBUILD antes de mergearlo**, sobre todo los copiados del AUR.
- Fijar versiones y checksums de las fuentes (regla 3 y 4 de
  [paquetes](05-paquetes.md)).
- Activar branch protection en `main` (ver [GitHub](03-github.md)).
