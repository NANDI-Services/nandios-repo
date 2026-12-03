# 18 · Menú de inicio (`nandios-menu`)

Menú de inicio propio de NandiOS, **al estilo Windows 11**, con el **celular a
la derecha en la misma ventana** (el panel "Vínculo móvil" de Windows 11).
Reemplaza al menú de KDE (Kickoff). Es un widget de Plasma escrito solo en QML:
`org.nandios.startmenu`, en `packages/nandios-menu/`.

## Qué tiene

| Zona | Contenido | De dónde sale |
|---|---|---|
| Arriba | Búsqueda "Buscá apps, configuración y archivos". Enter abre el primer resultado (resaltado en dorado) | `Kicker.RunnerModel` (los mismos buscadores que KRunner) |
| Fijadas | Grilla de 6 columnas, nombres en una línea con "…" | Favoritos de KActivities (`rootModel.favoritesModel`), compartidos con cualquier lanzador de Plasma |
| Recomendado | Apps y archivos usados hace poco, en dos columnas. Sin uso todavía: "Las apps y los archivos que uses van a aparecer acá" | `Kicker.RecentUsageModel` |
| Todas las aplicaciones | Lista alfabética con la letra en dorado; *Volver* | `rootModel.modelForRow(1)` (la fila 0 es el lugar de los favoritos) |
| Abajo | Foto y nombre del usuario; botón de apagado con suspender, reiniciar, apagar, bloquear y cerrar sesión | `KCoreAddons.KUser`, `Kicker.SystemModel` |
| Derecha | El celular: nombre, batería, *Ver y manejar*, *Fotos*, *Enviar archivos*, *Mensajes*, notificaciones, *Abrir Mi celular* | `PhonePane.qml` (ver [Mi celular](17-mi-celular.md)) |

- **Fijar / quitar:** clic derecho sobre una app (en Fijadas o en Todas) →
  *Fijar en Inicio* / *Quitar de Inicio*.
- **Tecla Windows:** el widget declara
  `"X-Plasma-Provides": ["org.kde.plasma.launchermenu"]`, así que Plasma lo trata
  como *el* menú: Meta y `activateLauncherMenu` lo abren.
- **Colores:** los de Plasma, o sea NandiDark (acento dorado).

## Cómo llega a cada usuario

- **Usuarios nuevos:** el layout del tema global
  (`nandios-branding/org.kde.plasma.desktop-layout.js`) arma el panel con el menú
  NandiOS primero, después la barra de tareas, la bandeja, el reloj y *Mostrar
  escritorio*. No incluye el paginador de escritorios virtuales (Windows no lo
  tiene). Si el widget no está instalado (`knownWidgetTypes`), usa el panel por
  defecto de Plasma. Los favoritos sembrados por el layout se importan a
  KActivities la primera vez (`favoritesPortedToKAstats`).
- **Usuarios que ya existían** (por ejemplo, instalaciones anteriores):
  `nandios-desktop-setup`, al iniciar sesión, cambia una sola vez el menú de KDE
  por el de NandiOS, quita el widget suelto del celular de la versión anterior,
  lo pone primero en el panel y **reinicia plasmashell una vez**. Plasma aplica un
  orden nuevo del panel (`AppletOrder`) recién al reiniciar: sin eso, el botón
  quedaba a la derecha de la barra (pasó en la prueba).

- **Es dependencia de `nandios-branding`, no opcional.** `pacman -Syu` actualiza
  paquetes pero no instala paquetes nuevos: si el menú fuera opcional, las PCs
  ya instaladas nunca lo recibirían (pasó en la primera prueba). Sin el menú
  instalado, el layout cae al panel por defecto de Plasma: nunca queda una
  barra sin botón de inicio.

- **Qué teléfono muestra:** el primero que esté **vinculado y accesible**
  según su propia interfaz (`isPaired && isReachable`). El filtro
  `Paired | Reachable` de `DevicesModel` significa "cualquiera de los dos": en la
  ISO live mostraba como conectado un teléfono que solo estaba en la misma red,
  sin vincular (en una oficina habría aparecido el celular de otra persona).
- Los textos de las notificaciones llegan con entidades HTML (`&quot;`): se
  muestran con `Text.StyledText`.

## Por qué un menú propio

Kickoff viene **compilado dentro de Plasma** (sus QML están dentro de
`org.kde.plasma.kickoff.so`): no se le puede agregar una columna sin copiarlo
entero. Un widget aparte al lado del botón no se abre *junto con* el menú. Por
eso NandiOS tiene su propio menú hecho con las mismas piezas que usa Kickoff
(`org.kde.plasma.private.kicker`, de `plasma-workspace`). Se tomó como referencia
el código de Kickoff de Plasma 6.8.3 (`applets/kickoff/main.qml`, `LeaveButtons.qml`).

## Riesgo y control

`org.kde.plasma.private.kicker` y los tipos QML de KDE Connect son internos: una
actualización de Plasma podría renombrarlos. El job `verify` instala el menú y
**falla si falta** cualquiera de `RootModel`, `RunnerModel`, `RecentUsageModel`,
`SystemModel`, `DevicesModel`, `NotificationsModel`,
`DeviceDbusInterfaceFactory`, `DeviceBatteryDbusInterfaceFactory`,
`ShareDbusInterfaceFactory` o `PluginChecker`, para enterarse antes que los
usuarios.

## Probar en la máquina virtual

```bash
# abrir el menú sin mouse (lo mismo que la tecla Windows)
qdbus6 org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.activateLauncherMenu
```

Con la consola de Proxmox: `qm sendkey <vmid> shift` despierta la pantalla si se
apagó por inactividad. Los clics con `qm monitor … mouse_move` no siempre llegan:
para revisar una vista, abrir una copia del QML con esa vista por defecto.
