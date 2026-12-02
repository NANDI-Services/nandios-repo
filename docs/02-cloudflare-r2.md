# 2 · Infraestructura en Cloudflare R2

> Todo lo de esta página **ya está creado** y funcionando. Sirve como registro
> de lo que existe y como receta para rehacerlo (otra cuenta, otro dominio o
> desastre).

## Qué existe hoy

| Recurso | Valor |
|---|---|
| Bucket R2 | `nandios-repo` (ubicación automática, clase Standard) |
| Acceso público | **solo** por dominio propio. La URL `r2.dev` queda desactivada |
| Dominio propio | `repo.rettercorp.com` (zona `rettercorp.com`), TLS mínimo 1.2 |
| Token de CI | `nandios-repo CI (GitHub Actions)`: token de **cuenta** |

## Paso a paso desde el panel

### 1. Crear el bucket

1. Panel de Cloudflare → **R2 Object Storage** → **Create bucket**.
2. Nombre: `nandios-repo`. Location: *Automatic*. Storage class: *Standard*.
3. **Create bucket**.

### 2. Acceso público con dominio propio

1. Bucket `nandios-repo` → **Settings** → **Custom Domains** → **Add**.
2. Dominio: `repo.rettercorp.com`. La zona tiene que estar en la misma cuenta
   de Cloudflare.
3. Cloudflare crea el registro DNS y el certificado solo. A los pocos minutos
   el estado pasa a **Active**.
4. Dejar **desactivado** *Public Development URL (r2.dev)*: esa URL tiene
   límites de tasa y no pasa por la caché.

> Durante los primeros minutos el dominio puede responder `403` o no resolver.
> Es normal mientras se activa.

### 3. Token para GitHub Actions (S3)

1. **R2 Object Storage** → **Manage API Tokens** → **Create Account API token**.
2. Permisos: **Object Read & Write**.
3. *Specify bucket(s)*: **solo** `nandios-repo`.
4. TTL: *Forever* (o con vencimiento, si se agenda la rotación).
5. Al crearlo, Cloudflare muestra una única vez:
   - **Access Key ID** → Secret `R2_ACCESS_KEY_ID`
   - **Secret Access Key** → Secret `R2_SECRET_ACCESS_KEY`
   - El endpoint `https://<ACCOUNT_ID>.r2.cloudflarestorage.com`: el
     `<ACCOUNT_ID>` va en el Secret `R2_ACCOUNT_ID`.

**Permisos exactos.** El token equivale a los grupos de permisos
*Workers R2 Storage Bucket Item Read* y *Workers R2 Storage Bucket Item Write*,
aplicados al recurso `com.cloudflare.edge.r2.bucket.<ACCOUNT_ID>_default_nandios-repo`.
No tiene permisos de administración (no puede crear ni borrar buckets) ni de
DNS ni de ninguna otra parte de la cuenta. Por eso el workflow usa
`RCLONE_CONFIG_R2_NO_CHECK_BUCKET=true`: el token no puede comprobar si el
bucket existe, solo trabajar sobre sus objetos.

### Equivalente por API (lo que se usó al crear todo)

```bash
API=https://api.cloudflare.com/client/v4
# Bucket
curl -X POST -H "Authorization: Bearer $CF_TOKEN" "$API/accounts/$ACC/r2/buckets" \
     -d '{"name":"nandios-repo"}'
# Dominio propio
curl -X POST -H "Authorization: Bearer $CF_TOKEN" \
     "$API/accounts/$ACC/r2/buckets/nandios-repo/domains/custom" \
     -d '{"domain":"repo.rettercorp.com","zoneId":"'$ZONE'","enabled":true,"minTLS":"1.2"}'
# Token limitado al bucket
curl -X POST -H "Authorization: Bearer $CF_TOKEN" "$API/accounts/$ACC/tokens" -d '{
  "name": "nandios-repo CI (GitHub Actions)",
  "policies": [{
    "effect": "allow",
    "resources": {"com.cloudflare.edge.r2.bucket.'$ACC'_default_nandios-repo": "*"},
    "permission_groups": [
      {"id": "2efd5506f9c8494dacb1fa10a3e7d5b6"},
      {"id": "6a018a9f2fc74eb6b293b0c548f38b39"}
    ]}]}'
```

Credenciales S3 de un token creado por API:

- **Access Key ID** = `result.id` del token
- **Secret Access Key** = `sha256(result.value)` en hexadecimal

## Caché

| Archivo | `Cache-Control` | Motivo |
|---|---|---|
| `*.pkg.tar.zst`, `*.sig` | `public, max-age=31536000, immutable` | Un nombre publicado nunca cambia de contenido |
| `nandios.db`, `nandios.files` y sus `.sig` | `no-cache, max-age=0` | Tiene que verse el cambio apenas se publica |
| `nandios.asc` | `no-cache, max-age=0` | Permite rotar la clave sin esperar a la caché |

Los headers los pone `rclone` al subir (`--header-upload`) y R2 los devuelve
tal cual.

## Costos

R2 no cobra egress (las descargas de los usuarios). Se paga almacenamiento
(10 GB/mes gratis) y operaciones: Clase A (escrituras y listados, 1 M/mes
gratis) y Clase B (lecturas, 10 M/mes gratis). Las lecturas que resuelve la
caché de Cloudflare no llegan a R2. Para un repo de distro chico o mediano el
costo esperado es prácticamente cero.
