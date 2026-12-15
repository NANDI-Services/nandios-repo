# 26 · Restablecer esta PC (`nandios-tools` 1.6.0)

Como "Restablecer este equipo" de Windows: si la PC anda mal y nada lo
arregló, NandiOS queda como recién instalado.

| Opción | Programas | Sistema | Escritorio | Archivos personales |
|---|---|---|---|---|
| **Conservar mis archivos** | Se quitan los instalados después; los de fábrica que falten vuelven | Se reparan los archivos dañados o modificados | Opcional (tildado): vuelve a como venía, con copia de respaldo | No se tocan |
| **Quitar todo** | Igual | Igual | Vacío | **Se borran** (cada carpeta personal queda como `/etc/skel`) |

En las dos se mantienen el usuario, la contraseña y las redes Wi-Fi guardadas.

**Los programas no vuelven a versiones viejas**: quedan en la versión actual,
como Windows reinstala el Windows de hoy. En Arch, volver meses atrás rompe más
de lo que arregla.

## Cómo funciona

1. **Ventana** `nandios-restablecer` (menú, y en *Mi PC anda mal* → "Último
   recurso"): elegir opción → "Esto es lo que va a pasar" con **los programas
   que se quitan, por su nombre** (`nandios-reset plan`) → confirmar. *Quitar
   todo* pide escribir **BORRAR** y ofrece hacer una copia antes.
2. `pkexec nandios-reset schedule keep|keep-desktop|all` (polkit
   `org.nandios.reset`: **siempre** pide la contraseña, nunca la recuerda):
   guarda una instantánea "Antes de restablecer la PC" (importante) y deja
   `/var/lib/nandios/reset-pending`. La PC se reinicia.
3. Al arrancar, `nandios-reset.service` (antes del administrador de sesiones:
   nadie tiene el escritorio abierto) hace el trabajo con mensajes en la
   pantalla de arranque ("Restableciendo la PC: … No la apagues."):
   - quita los paquetes explícitos que no están en la lista de fábrica
     (`pacman -Rns`; si uno falla por dependencias, sigue uno por uno) y las
     apps Flatpak que no vinieron de fábrica (sistema y de cada usuario);
   - reinstala los de fábrica que falten (si hay internet);
   - vuelve a correr `nandios-drivers` (el driver NVIDIA pudo haberse instalado
     después, con el Modo juegos);
   - repara: `pacman -Qkk` y reinstala los paquetes con archivos de `/usr` o
     `/boot` cambiados;
   - escritorio (`keep-desktop`): mueve la configuración de Plasma/KDE
     (`plasma-*`, `kdeglobals`, `kwinrc`, atajos, `autostart`, `mimeapps.list`,
     GTK, `~/.local/share/plasma*`, `kactivitymanagerd`, `kscreen`) a
     `~/.config/nandios-restablecer-FECHA/` y borra el estado de
     `nandios-desktop-setup`, que al entrar vuelve a poner íconos, anclados,
     menú y atajos;
   - todo (`all`): vacía cada carpeta personal, copia `/etc/skel` y limpia la
     cuarentena y el historial de Seguridad.
   Nunca corre dos veces: lo primero que hace es renombrar el pendiente.
   Registro: `/var/log/nandios-reset.log`.

## Lista "de fábrica"

`/var/lib/nandios/factory-packages` (paquetes explícitos) y
`factory-flatpaks`:

- **Instalaciones nuevas:** el instalador la toma al final
  (`shellprocess-finalize`, después de la selección de apps y del driver),
  sumando lo que quedó para el primer arranque (`firstboot-packages`,
  `firstboot-flatpaks`). **Nunca en la ISO**: el instalador cambia la
  selección después.
- **PCs instaladas antes de 1.6.0:** se toma el día que llega la
  actualización (lo instalado hasta ese día cuenta como de fábrica).

## Probado en la VM 900

Lista de fábrica tomada, `cowsay` instalado "después", archivo
`Documentos/mi-trabajo.txt`. "Conservar mis archivos" con escritorio →
reinicio: la pantalla de arranque mostró los mensajes; `cowsay` quitado, el
archivo intacto, la configuración del escritorio en
`nandios-restablecer-20261203-1446`, y al entrar el escritorio volvió a armarse
de fábrica (íconos, Chrome anclado, menú, Ctrl+Alt+Supr, Bienvenida).
La revisión de integridad tardó ~6 minutos en la VM.

Falta probar en una PC real: *Quitar todo*.

## Solo la cuenta que lo pide (`nandios-tools` 1.13.1)

"Quitar todo" y "volver el escritorio" actúan únicamente sobre la carpeta de
quien pidió el restablecimiento. Las demás cuentas no se tocan, y tampoco los
discos o particiones montados dentro de la carpeta. Antes de vender o regalar
una PC con varias cuentas hay que borrar las otras desde Configuración.
