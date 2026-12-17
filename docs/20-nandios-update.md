# 20 · NandiOS Update (`nandios-tools`)

Actualizaciones como **Windows Update**: se instalan solas, avisan cuando hace
falta reiniciar y se pueden deshacer con un clic. Nadie tiene que abrir una
terminal ni escribir `pacman`.

## Piezas

| Pieza | Qué hace |
|---|---|
| `nandios-update.timer` (sistema) | Todos los días a las **10:00 y 22:00** (± 1 h al azar). `Persistent=true`: si la PC estaba apagada a esa hora, corre al arrancar. Habilitado por el paquete |
| `/usr/lib/nandios/nandios-update-helper auto` | Actualiza si la PC está **enchufada**, la conexión **no es medida** y NANDI **no pausó** la flota |
| `nandios-update` (app) | Estado, *Actualizar ahora*, *Reiniciar ahora*, lista de pendientes, **Volver atrás** y la casilla de actualizaciones automáticas |
| `nandios-update-notify.timer` (cada usuario) | Al iniciar sesión y cada 30 min avisa **una vez** por actualización: "NandiOS se actualizó", "Reiniciá para terminar…", "No se pudo actualizar", con el botón *Abrir NandiOS Update* |
| polkit `org.nandios.update` | La persona sentada frente a la PC actualiza, deshace o apaga las automáticas **sin contraseña**, como en Windows. El ayudante solo acepta esas operaciones fijas |

Estado compartido: `/var/lib/nandios-update/state` (`last_run`, `result`,
`count`, `reboot_needed`, `message`). Registro: `/var/log/nandios-update.log`.

## Cómo actualiza

1. Si quedó el bloqueo de pacman de un corte de luz (sin pacman corriendo), lo quita.
2. `pacman -Sy archlinux-keyring nandios-keyring` y después `pacman -Su`: el
   orden que recomienda Arch, y **nunca una actualización parcial**. snap-pac
   guarda una instantánea antes y otra después.
3. `flatpak update` (Chrome y las demás apps de Flathub) y `paccache -rk2`.
4. "Reiniciá" si el kernel que corre ya no está instalado o si pacman instaló
   algo de la lista `RESTART_PKGS` del ayudante (sistema, video, escritorio,
   códigos Alt: recién andan en la próxima sesión). La marca es
   `/run/nandios-update-reboot`: se borra sola al reiniciar. Las apps de
   Flathub no la ponen.

Si pacman falla (un conflicto que pide confirmación, sin conexión), no se
instala nada a medias: el estado queda en `error` y el usuario recibe el aviso.

## Volver atrás

La app lista los pares de instantáneas pre/post de pacman
(`snapper --csvout list`) y *Deshacer* ejecuta
`snapper -c root undochange PRE..POST`: los archivos del sistema vuelven a
como estaban antes de esa actualización, **sin tocar `/home`**. Después pide
reiniciar. El ayudante solo acepta un par pre/post real de la configuración
`root`.

Para listar las instantáneas como usuario, la configuración de snapper tiene
`ALLOW_GROUPS="wheel"` (lo pone el instalador, y el paquete en PCs ya
instaladas).

## Pausa de flota: NANDI frena las actualizaciones de todas las PCs

Cada tanto Arch publica una actualización que pide pasos manuales
(<https://archlinux.org/news/>). Para que ninguna PC con NandiOS la instale
sola antes de revisarla:

1. Editar `policy/updates.txt` en este repo: `hold=1` y un `message=` para el
   usuario (por ejemplo "NANDI está revisando una actualización. Se instala en
   unos días.").
2. Commit y push: el workflow la publica en
   `https://repo.rettercorp.com/policy/updates.txt` (sin caché).
3. Cada PC la lee antes de la actualización automática: con `hold=1` no
   actualiza y muestra el mensaje. *Actualizar ahora* sigue funcionando, con
   el aviso.
4. Cuando el paquete conflictivo está resuelto (por ejemplo, con un paquete
   en `[nandios]` que haga los pasos), volver a `hold=0`.

Sin internet o sin el archivo, la pausa no aplica (no bloquea actualizaciones
por un error de red).

## Probar

```bash
systemctl list-timers nandios-update.timer
sudo /usr/lib/nandios/nandios-update-helper apply      # lo que hace el botón
cat /var/lib/nandios-update/state
/usr/lib/nandios/nandios-update-notify                 # aviso del usuario
```

## Errores corregidos (1.2.1)

Detectados en la primera PC real (2026-12-03): la app decía **"Tu PC está al
día"** y no se instalaba nada.

1. **`checkupdates` siempre fallaba.** Necesita `fakeroot` (dependencia
   opcional de `pacman-contrib`) y no estaba instalado. La app tomaba
   cualquier falla como "no hay actualizaciones". Ahora `fakeroot` es
   dependencia, y la app distingue los códigos de salida: 0 = hay, 2 = no hay,
   otro = **"No se pudo buscar actualizaciones"** (ámbar) con la explicación.
2. **El timer automático no volvía a dispararse.** Con
   `OnBootSec=20min` + `OnUnitActiveSec=12h` + `Persistent=true`, después de
   un reinicio quedó *elapsed* (`NEXT` = infinito) y nunca corrió. Ahora usa
   `OnCalendar` (10:00 y 22:00). El `post_upgrade` hace `daemon-reload` y
   reinicia el timer para que el horario nuevo reemplace al viejo.

Para revisar una PC: `systemctl list-timers nandios-update.timer` (tiene que
mostrar una fecha en `NEXT`) y `cat /var/lib/nandios-update/state`.

## Ventana sin consola (1.3.0)

Pedido: "que el usuario no se asuste". La ventana ya no muestra la salida de
pacman; muestra lo mismo que Windows Update:

- **Barra de progreso** y un estado en palabras: *Buscando actualizaciones…*,
  *Descargando N actualizaciones…*, *Instalando… 45 %*, *Terminando…*,
  *Actualizando apps de Flathub…*.
- **Una fila por actualización**, con ícono, nombre y estado (*Pendiente*,
  *Instalando… 3 de 23*, *✔ Instalado*, *No se instaló*). Los nombres se
  arman así (`build_items`, primera regla que coincide):
  1. reglas fijas para lo que la gente no conoce por nombre: *Núcleo del
     sistema (Linux)*, *Controladores de hardware*, *Driver de video NVIDIA*,
     *Controladores de video*, *Sonido*, *Redes, Wi-Fi y Bluetooth*,
     *Impresoras y escáneres*, *Base del sistema*, *Arranque y protección del
     sistema*, *Mejoras de NandiOS*, *Tipografías*;
  2. grupos de pacman en una sola fila: *Escritorio KDE Plasma*
     (`plasma`), *Bibliotecas del escritorio (KDE)* (`kf6`), *Bibliotecas de
     ventanas (Qt)* (`qt6`), *Sistema gráfico* (`xorg`);
  3. apps con su nombre de verdad, leído de su `.desktop`
     (`Name[es_AR]` → `Name[es]` → `Name`) y su ícono: *Kate*, *Gwenview*;
  4. el resto: *Componentes del sistema* (si es uno solo, dice cuál).
- **Ver detalles** muestra la salida técnica, para soporte.
- *Volver atrás* describe cada instantánea en palabras (*Actualización del
  sistema*, *Instalación de programas*, *Desinstalación de programas*) en vez
  del comando de pacman.
- Cerrar la ventana durante una actualización **no la corta**: se oculta y la
  app termina cuando pacman termina (Qt mata el proceso hijo si la app se
  cierra, y eso dejaría pacman a medias).

### Protocolo con `nandios-update-helper`

El ayudante imprime líneas `@@` que la ventana interpreta (el resto va a
*Ver detalles*):

| Línea | Significado |
|---|---|
| `@@phase sync\|download\|install\|hooks\|apps\|clean\|undo` | Paso actual |
| `@@list <paquete> <versión vieja> <versión nueva>` | Cada actualización de pacman, antes de instalar |
| `@@pkg <n> <total> <paquete>` | pacman instala el paquete n de total |
| `@@done uptodate\|ok\|error\|busy` | Resultado |

pacman corre con `LC_ALL=C` para que `awk` reconozca siempre
`( 3/12) upgrading mesa` (pacman rellena el número con espacios).

Probado en la VM 900 bajando de versión Kate, Gwenview, cuatro paquetes de
NandiOS y `python-certifi`, y actualizando desde la ventana: filas
*Gwenview*, *Kate*, *Mejoras de NandiOS (5 componentes)*,
*Componentes del sistema*, todas en *✔ Instalado*, y "Tu PC está al día".

## NandiOS y Arch, por separado (1.3.2)

NandiOS Update siempre actualizó **todo**: los paquetes de `[nandios]` y los
de Arch (`core`, `extra`, `multilib`) en el mismo `pacman -Su`, más Flathub.
Desde 1.3.2 la ventana lo muestra separado, con una explicación corta en
cada grupo:

| Grupo | Qué entra | Explicación que ve el usuario |
|---|---|---|
| **De NandiOS** | Paquetes del repo `[nandios]` (`pacman -Sl nandios`; si no se puede leer, los que empiezan con `nandios-`/`nandi-`) | Programas y mejoras que publica NANDI; probados antes de publicarlos |
| **Apps de la Tienda (Flathub)** | `flatpak remote-ls --updates` | Apps instaladas desde la Tienda; no tocan el sistema |
| **Del sistema (Arch Linux)** | Todo lo demás | NandiOS está construido sobre Arch, que publica el núcleo, el escritorio, los drivers y los programas de base; NANDI puede pausarlas |

Los paquetes de NandiOS tienen nombres fijos (`NANDIOS_NAMES`: *Mi celular*,
*Menú de inicio*, *Apariencia de NandiOS*, *Ajustes de fábrica de NandiOS*,
*Modo juegos*, *Instalador de NandiOS*…) o el de su `.desktop` (las Craft
apps). Los de Arch se agrupan como antes. El estado de arriba resume:
"Hay 7 actualizaciones disponibles (4 de NandiOS, 3 del sistema)".

## No se corta por la mitad (`nandios-tools` 1.13.1)

- Mientras pacman o snapper cambian el sistema, `systemd-inhibit` frena el
  apagado, la suspensión y el cierre de la tapa.
- "Actualizar ahora" y "Deshacer" corren como unidad propia (`systemd-run`):
  cerrar la sesión no mata a pacman.
- Si systemd pide parar, el script termina el paso en curso (hasta 30 minutos).
- El primer arranque (`nandios-defaults` 1.6.1) hace lo mismo.
