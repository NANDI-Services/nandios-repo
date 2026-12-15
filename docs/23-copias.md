# 23 · Copias de seguridad (`nandios-backup`)

Como el **"Historial de archivos" de Windows**: se elige un disco externo una
vez y, cada día que está conectado, NandiOS copia los archivos del usuario.
Las copias son **carpetas comunes con fecha**: para recuperar algo alcanza con
abrir la copia y copiar el archivo de vuelta, sin programas especiales.

## Cómo se usa

- **Al enchufar un disco externo** (USB o extraíble con ext4, btrfs, xfs, NTFS,
  exFAT o FAT), si todavía no hay disco de copias: notificación
  *"¿Usar «Disco» para copias de seguridad?"* → **Usar este disco** abre la app y
  hace la primera copia. Se pregunta una sola vez por disco.
- **Todos los días**: el timer de usuario `nandios-backup.timer` (cada 15 min)
  copia si el disco está conectado y la última copia tiene más de 20 h. Monta
  el disco solo (`udisksctl`, sin contraseña para medios extraíbles) y avisa al
  empezar y al terminar.
- **App "Copias de seguridad"**: estado (última copia, disco conectado o no),
  *Hacer una copia ahora*, lista de copias con *Abrir* (Dolphin), *Cambiar de
  disco* y la casilla de copias automáticas.
- **Mi PC anda mal** avisa si nunca se configuraron o si pasaron más de dos
  semanas sin copia.

## Montar el disco sin estar mirando

La copia diaria corre como servicio de usuario (`systemd --user`), **fuera de
la sesión gráfica**, y ahí udisks no deja montar discos sin contraseña. En la
prueba el disco nunca se montaba. Dos piezas lo resuelven:

- `/etc/xdg/kded_device_automounterrc`: KDE monta los discos USB **al
  enchufarlos**, como Windows (KDE viene con esto apagado).
- `/usr/share/polkit-1/rules.d/50-nandios-backup-mount.rules`: los
  administradores de la PC (grupo `wheel`) pueden montar **medios extraíbles**
  sin contraseña también desde segundo plano. Los discos del sistema
  (`filesystem-mount-system`) no cambian.

Además, Arch no trae el comando `hostname`: la carpeta usa `uname -n`.

## Qué se copia y cómo

Las carpetas del usuario, con su nombre real (`xdg-user-dir`): Documentos,
Imágenes, Escritorio, Música, Vídeos y Descargas. No el sistema ni los
programas: se reinstalan y además tienen sus instantáneas
([NandiOS Update](20-nandios-update.md)).

```
DISCO/NandiOS-Copias/<equipo>-<usuario>/2026-12-03_1015/Documentos/…
                                        2026-12-04_0930/…
```

- `rsync -a` a `FECHA.partial` y, al terminar, se renombra a `FECHA`: una copia
  cortada (disco desenchufado) nunca cuenta como copia, y la próxima la borra.
- **ext4 / btrfs / xfs / NTFS:** cada carpeta usa `--link-dest` a la misma
  carpeta de la copia anterior: los archivos que no cambiaron son enlaces duros
  y no ocupan lugar otra vez (como Time Machine). Se guardan las últimas 30.
  Verificado en la VM: un archivo sin cambios tiene el mismo inodo (2 enlaces)
  en dos copias seguidas; uno modificado, uno distinto en cada copia.
- **exFAT / FAT** (sin enlaces duros): cada copia es completa; se guardan 3.
- Lo que ya había en el disco no se toca.

Configuración: `~/.config/nandios-backup.conf` (`uuid`, `label`, `enabled`,
`last`). Registro: `~/.local/state/nandios/backup.log`.

## Seguridad

La lista de discos sale de `lsblk -J` y se lee con Python, **sin `eval`**: la
etiqueta de un pendrive es texto ajeno (una etiqueta `$(…)` no debe ejecutar
nada). Todo corre como el usuario, sin permisos de administrador, salvo un
caso: un disco **ext4** recién formateado tiene su carpeta principal de *root*
y el usuario no puede escribir. *Hacer una copia ahora* pide entonces la
contraseña una vez y `nandios-fix backup-dir` crea `NandiOS-Copias` a nombre
del usuario. Solo acepta un punto de montaje del propio usuario en
`/run/media/<usuario>/<disco>`. La copia automática no pide contraseña: avisa
que hay que abrir la app. Los discos que vienen de fábrica (exFAT o NTFS) no
tienen este problema.

## Copias con errores y disco lleno (`nandios-tools` 1.13.1)

- Si `rsync` falla, la carpeta queda como `AAAA-MM-DD_HHMM-incompleta`: no
  cuenta, no borra ninguna copia buena y se guardan como mucho dos.
- Con el disco lleno se borran las copias más viejas para hacer lugar, pero
  nunca la última buena.
- En FAT32 los archivos de 4 GB o más no entran: se saltean y se avisa.
- Después de un fallo, la copia automática reintenta a las 6 horas.
