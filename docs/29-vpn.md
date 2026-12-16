# 29 · Mis VPN: el ícono junto al reloj (`nandios-tools` 1.7.0)

Un escudo en la barra, junto al reloj, para **ver y manejar las VPN** sin
terminal. Lo que antes quedaba escondido (un WireGuard instalado a mano, el
1.1.1.1 / WARP de Cloudflare) ahora se prende y se apaga con un clic.

## Qué muestra

| Ícono | Significa |
|---|---|
| Escudo gris con candado | No hay ninguna VPN conectada |
| Escudo dorado con tilde | Hay al menos una VPN conectada (el nombre sale al pasar el mouse) |

- **Clic** en el escudo: abre la ventana **Mis VPN** (una tarjeta por VPN con
  su estado y el botón *Conectar / Desconectar*).
- **Clic derecho**: el mismo conectar/desconectar como menú, sin abrir nada.
- También está en el menú de aplicaciones como **Mis VPN**.

Se actualiza solo cada 5 segundos, así que si una VPN se cae o se prende desde
otro lado, el ícono lo refleja.

## Qué VPN maneja

1. **Las guardadas en NetworkManager**: WireGuard, OpenVPN y las demás
   (`nmcli -t -f NAME,UUID,TYPE connection show`, tipos `wireguard` y `vpn`).
   Conectar/desconectar es `nmcli connection up|down uuid …`, por lo tanto
   también aparecen en el applet de redes de Plasma y al revés.
2. **Cloudflare WARP**, si el comando `warp-cli` está en la PC: la VPN gratis
   de *Seguridad de NandiOS* **o** la que la persona instaló por su cuenta
   (misma `warp-svc`).

### Agregar una VPN

*Agregar VPN desde un archivo…* (ventana o menú): se elige el `.conf`
(WireGuard) o el `.ovpn` (OpenVPN) que dio el proveedor o el router y se
importa con `nmcli connection import type wireguard|openvpn file …`. Queda
guardada para siempre. *Quitar* la borra de esta PC (no toca nada en el
servidor). *Ajustes de red* abre la configuración completa de Plasma para lo
que no entre en lo simple (claves, DNS, rutas).

La tarjeta «Encontré WireGuard de antes» sale solo si hay un servicio
`wg-quick@…` habilitado o activo (1.13.4). Antes miraba si existía
`/etc/wireguard`, que el paquete crea siempre, y aparecía en una PC recién
instalada.

> Un WireGuard hecho a mano con `wg-quick` **no** aparece: no está en
> NetworkManager. Importando su `.conf` acá queda manejado desde el escudo (y
> ya no hace falta `wg-quick`).

*Ver mi IP pública* consulta `cloudflare.com/cdn-cgi/trace` solo cuando se
toca el botón, e indica si la salida pasa por WARP.

### «Device is unmanaged» (1.7.2)

Si una interfaz `wg0` quedó creada por `wg-quick`, NetworkManager no puede
tomarla y falla con *Activation failed because the device is unmanaged*. El
escudo lo detecta, pide la contraseña una vez y `nandios-vpn-helper release
NOMBRE` apaga lo de `wg-quick` (servicio o `wg-quick down`) y borra esa interfaz
(solo si es WireGuard); después reintenta solo. Los `.conf` no se tocan.

## Cómo arranca

- `nandios-vpn.service`, **servicio de usuario** habilitado para todos
  (`systemctl --global enable`, igual que `nandios-avisos`). Arranca con la
  sesión en modo `--tray` (solo el ícono). Si se cae, systemd lo levanta.
- Cerrar la ventana **no** cierra el ícono.
- Las personas que ya tenían NandiOS lo reciben con NandiOS Update y les
  aparece **al próximo inicio de sesión** (o con
  `systemctl --user start nandios-vpn`).
- `nandios-tools` pasa a depender de `wireguard-tools` y de
  `networkmanager-openvpn`: sin el complemento, NetworkManager no sabe
  importar ni conectar un `.ovpn` (WireGuard va por el kernel, no necesita
  complemento).

## Reglas de seguridad de la conexión

- **WARP nunca deja sin internet:** al conectarlo desde el escudo se verifica
  que haya internet; si no la hay, se desconecta solo y avisa «La VPN no anduvo
  en esta red: seguís conectado a internet sin VPN» (la misma regla de
  `nandios-warp`).
- **Una sola VPN a la vez, la de la persona manda.** Hasta ahora, al subir un
  WireGuard/OpenVPN de NetworkManager, `nandios-warp apply` no sabía que existía
  y WARP podía quedar **encima**, con dos VPN apiladas (se corta internet).
  `nandios-security` 1.2.2 corrige dos cosas:
  - `nandios-warp apply`: si hay una VPN de NetworkManager activa (`wireguard`
    o `vpn`), WARP se desconecta y no se vuelve a prender sola.
  - `nandios-security-helper zone-auto`: una VPN (`wireguard`, `vpn`, `tun`) no
    es una "red": ya no se le asigna zona pública/privada ni se pausa WARP por ella.
- Las contraseñas/claves de las VPN las guarda NetworkManager (no este programa).
  Si falta una, el mensaje lo dice en criollo y lleva a *Ajustes de red*.

## Mensajes en criollo

| nmcli / warp-cli dice | La persona lee |
|---|---|
| `Secrets were required` | Esta VPN necesita una contraseña o clave que todavía no está guardada. Abrí «Ajustes de red» y completala. |
| `Connection activation timed out` | La VPN no respondió a tiempo. Revisá que tengas internet y que los datos del servidor sean correctos. |
| `Registration Missing` | WARP todavía no está activada. Activala en «Seguridad de NandiOS». |
| sin internet por la VPN (WARP) | La VPN no anduvo en esta red: seguís conectado a internet sin VPN. |

## Límites conocidos

- WARP sigue su regla automática (se prende en Wi-Fi públicas y se apaga en
  privadas al **cambiar de red**). Si se lo prende a mano en una red privada,
  queda así hasta el próximo cambio de red. Si hiciera falta un "siempre
  prendida" es un modo más en `security.conf` (`vpn=siempre`).
- Si la persona instala la app oficial de Cloudflare con su propia bandeja
  (`warp-taskbar`), verá **dos** íconos para WARP. Funcionan, pero conviene
  usar solo uno.
- En Wayland, Plasma decide dónde sale la ventana: no hay un globo pegado al
  escudo, es una ventana común.
