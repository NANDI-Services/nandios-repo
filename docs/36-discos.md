# 36 · Un disco no abre (`nandios-discos`, en `nandios-tools`)

Arregla los discos y pendrives que dejaron de abrir después de un corte de
luz o de apagar la PC a la fuerza. Pensado para quien viene de Windows y no
sabe qué es un «volumen sucio».

## Qué pasa

NTFS (el formato de Windows) lleva una marca de «volumen sucio» que se
enciende al abrir el disco y se apaga al cerrarlo bien. Si la PC se apaga de
golpe, la marca queda puesta y el índice de archivos (`$MFT` y su copia
`$MFTMirr`) puede quedar desparejo. El sistema se niega a abrir un disco así
para no empeorarlo, y el explorador de archivos lo muestra como si la
contraseña fuera incorrecta (lo que se pide es la del usuario; no es ese el
problema).

## Qué hace

1. **Detecta** las particiones con datos que no están abiertas. Oculta las del
   sistema y las reservadas de Windows (recuperación, EFI, «Reservado para el
   sistema»).
2. **Revisa sin modificar nada** y lo explica en palabras simples.
3. **Repara con un clic**, si es seguro, intenta abrir el disco y ofrece
   mostrar la carpeta.

Está en el menú como **Un disco no abre**. También se puede abrir directo
sobre un disco: `nandios-discos --dispositivo /dev/sdXN`.

| Formato | Reparación |
|---|---|
| NTFS | `ntfsfix -d`: limpia la marca, arregla `$MFTMirr`. **No** sigue si Windows dejó el disco hibernado. |
| ext4 | `e2fsck -p` (solo arreglos automáticos seguros) |
| FAT / exFAT | `fsck.fat -a` / `fsck.exfat -p` |
| XFS | montar y desmontar (reproduce el journal); `xfs_repair` solo si eso falla, nunca con `-L` |
| btrfs | solo montar con `usebackuproot`; **jamás** `btrfs check --repair` |
| LUKS / BitLocker | no los toca: hay que desbloquearlos primero |

ext4, btrfs y xfs se reparan solos al montar; en la práctica esta herramienta
sirve sobre todo para NTFS, FAT y exFAT.

## Qué NO hace

No formatea, no usa `-y`, no borra la hibernación de Windows y no repara si el
disco reporta fallo SMART (primero hay que copiar los datos). Si la revisión
encuentra daños que no son el desfase típico de un corte de luz, se detiene y
dice que no lo formatee y pida ayuda.

## Seguridad del ayudante (`/usr/lib/nandios/nandios-disk-helper`)

Corre como root por `pkexec` (polkit `org.nandios.disk`: contraseña una vez,
se recuerda unos minutos). Solo acepta `check` y `repair`, solo sobre
`/dev/*` que sea una partición (o un disco sin particiones), y rechaza lo
montado en `/`, `/boot`, `/home`, `/usr`, `/var`, swap y los discos enteros.
No interpreta etiquetas ni nombres que vengan del disco. El listado de
discos lo hace la ventana, como usuario. Registro en
`/var/log/nandios/reparar-discos.log`.

## Pruebas

`scripts/test-nandios-disk-helper.sh` corre 17 pruebas sin root con imágenes
de disco (incluye el desfase de `$MFTMirr` de un corte de luz) y las
validaciones de seguridad.

**Probado en una PC con NandiOS** (23/12/2026): un disco de datos NTFS interno
que no montaba se revisó y reparó con `pkexec` y quedó montado.

La prueba de montaje se hace en un espacio de montaje privado (`unshare`): si el
`umount` falla, el disco no queda montado ni bloquea la reparación. La marca de
sucio se lee con `ntfsinfo`, porque `ntfsfix -n` no la informa.

**Sin probar todavía:** disco hibernado, cifrado y SMART con falla.

## Para después

- Aviso automático cuando un montaje falle por volumen sucio («Tu disco no se
  cerró bien. ¿Reparar?»), escuchando `udisks2`.
- Botón «Reparar» en *Este equipo* (docs/31).
