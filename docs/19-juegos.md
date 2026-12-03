# 19 · Modo juegos y drivers (`nandios-gaming`, `nandios-drivers`)

Como el botón *Install gaming packages* de CachyOS: con una casilla al
instalar, o un botón después, la PC queda lista para jugar, sin comandos.

## Cómo se activa

| Cuándo | Cómo |
|---|---|
| Al instalar | Grupo *Gaming* → **"Voy a jugar en esta PC"** (paquete `nandios-gaming`) |
| Después | Bienvenida → tarjeta **Juegos** → *Preparar la PC para juegos*, o en el menú: **"Modo juegos"**. Abre la ventana `nandios-juegos` (sin terminal). Si Steam ya está, la tarjeta muestra *Abrir Steam* |

Si se tildó al instalar pero no había internet en ese momento, lo instala solo
`nandios-firstboot-packages.service` en el primer arranque (ver
[15-instalador](15-instalador.md#módulo-nandiosapps)). Mientras tanto la
ventana *Modo juegos* dice "Se está instalando solo".

### La ventana `nandios-juegos` (en `nandios-tools`, desde 1.2.0)

**Cero terminal.** Corre `pkexec /usr/bin/nandios-gaming-setup` y muestra:

- tres pasos con ✔ / ● / ○: descargar e instalar, driver de video, ajustes,
- una barra de progreso: ocupada mientras descarga, y después avanza con las
  líneas de pacman `(n/m) installing paquete` (el script fija
  `LC_ALL=C.UTF-8` para que esas líneas no dependan del idioma),
- al terminar: *Reiniciar ahora* y *Abrir Steam*,
- si falla, el motivo en castellano (red o "algo falló") y *Probar de nuevo*;
  la salida completa queda detrás de **Ver detalles** para el soporte.

No se puede cerrar mientras pacman trabaja. Si se cancela la contraseña,
vuelve al inicio sin error.

El script habla con la ventana con líneas `@@`: `@@step wait|download|drivers|settings`,
`@@retry N`, `@@done`, `@@error net|other` (`net` si tampoco responde
`repo.rettercorp.com/policy/updates.txt`).

`nandios-gaming-setup` (en `nandios-defaults`, siempre instalado):
`pacman -Syu nandios-gaming` (nunca `-Sy` solo: en Arch una actualización
parcial puede romper el sistema), `nandios-drivers`, y suma a cada usuario al
grupo `gamemode`. Si otro pacman está corriendo (actualización automática),
espera a que termine en vez de fallar.

Si `pacman` falla (Wi-Fi que recién se conecta, DNS que responde tarde:
visto en una PC real con *Resolving timed out after 10000 milliseconds*),
reintenta **3 veces con 20 s de espera**. Si igual falla, explica que es la
conexión y sugiere volver a tocar *Modo juegos* o usar *¿Algo no anda?*.

## Qué instala `nandios-gaming`

| Para qué | Paquetes |
|---|---|
| Tiendas | Steam, Heroic (`[nandios]`), Lutris |
| Juegos de Windows fuera de Steam | `wine-staging`, `winetricks`, `umu-launcher` (Proton fuera de Steam), `vkd3d` 32/64 bits |
| Rendimiento y FPS | GameMode 32/64, MangoHud 32/64 + GOverlay (para configurarlo), Gamescope |
| Vulkan | cargador 32/64, `vulkan-radeon` y `vulkan-intel` 32/64 (livianos, van siempre), `lib32-mesa` |
| Sonido de juegos de 32 bits | `lib32-pipewire`, `lib32-libpulse` |
| Joysticks | `steam-devices` (reglas udev: Steam, PlayStation, Xbox y otros) |

Ajustes (se aplican al instalar, sin reiniciar):

- `/usr/lib/sysctl.d/80-nandios-gaming.conf`:
  `vm.max_map_count = 2147483642` (valor de SteamOS y CachyOS; algunos juegos
  se cierran con menos) y `kernel.split_lock_mitigate = 0` (con la mitigación,
  varios juegos de Windows se traban; SteamOS la apaga).
- `/usr/lib/modules-load.d/nandios-ntsync.conf`: carga **NTSYNC**, que Wine 10+
  y Proton usan para sincronizar más rápido. El kernel lo trae pero no lo carga.
- Grupo `gamemode` para los usuarios (GameMode sube la prioridad del juego).

Para usar GameMode y MangoHud en un juego de Steam: *Propiedades → Opciones
de lanzamiento* → `gamemoderun mangohud %command%`. Lutris y Heroic tienen
GameMode como opción propia.

**Qué no se copió de CachyOS:** su Proton propio (`proton-cachyos`). Steam trae
Proton y lo actualiza solo. Quien necesite Proton-GE lo agrega con ProtonPlus.

## Drivers de video (`nandios-drivers`)

Hasta ahora NandiOS nunca instalaba el driver de NVIDIA, ni para el escritorio.
`/usr/lib/nandios/nandios-drivers` lee `/sys/bus/pci/devices` (clase `0x03`,
placas de video) y:

| Placa | Qué hace |
|---|---|
| AMD, Intel | Nada: Mesa ya está |
| NVIDIA Turing o más nueva (GTX 16xx, RTX; id PCI ≥ `0x1e00`) | `nvidia-open`, `nvidia-utils`, `lib32-nvidia-utils`; en notebooks con otra placa integrada, también `nvidia-prime` (`prime-run juego`) |
| NVIDIA más vieja (GTX 10xx y anteriores) | Nada: queda con `nouveau`. `nvidia-open` no la soporta y su driver no está en los repos oficiales; instalarlo dejaría la pantalla negra |

Lo corre **el instalador, siempre** (paso `shellprocess@finalize`, con 15 min
de tiempo por la descarga), y `nandios-gaming-setup`.
`nandios-drivers --check` solo informa.

## Verificación en CI

El job `verify` resuelve todo el árbol de `nandios-gaming` sin descargarlo
(`pacman -S --print`), para detectar conflictos o paquetes que dejaron de
existir, y ejecuta `nandios-drivers --check`.
