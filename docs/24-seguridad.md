# 24 · Seguridad de NandiOS (`nandios-security`)

El centro de seguridad de NANDI, como **Seguridad de Windows**: protección
encendida de fábrica, una ventana que dice en criollo cómo está la PC, y
avisos cuando la protección hace algo. NANDI se dedica a ciberseguridad: este
es el fuerte de NandiOS.

Decisiones (con el dueño del proyecto, 2026-12-03): **firewalld con zonas**,
**ClamAV según la RAM**, **Quad9** para la navegación protegida, **AppArmor
activado por defecto**. rkhunter se descartó: en Arch da muchas falsas
alarmas, y para alguien que no es técnico una falsa alarma es peor que ninguna.

## Cómo llega a cada PC

`nandios-defaults` (1.4.8) depende de `nandios-security`: las PCs ya
instaladas lo reciben con la próxima actualización (NandiOS Update), y la ISO
lo trae por el catálogo (reemplaza a `ufw`). El instalador habilita
`firewalld` en lugar de `ufw`. AppArmor queda activo desde el reinicio
siguiente.

Probado en la VM 900 tras reiniciar: AppArmor activo (161 perfiles, 78 en
modo estricto), todos los servicios arriba sin fallas, y **0 rechazos de
AppArmor** abriendo Dolphin, Kate, Configuración y Chrome (Flatpak), que
navegó normalmente por Quad9.

## Capas

| Capa | Qué hace | Con qué |
|---|---|---|
| Firewall | Bloquea todo lo entrante salvo lo que NandiOS usa. En redes públicas, nada | firewalld + zonas `nandios-privada` / `nandios-publica` |
| Antivirus | Tiempo real (≥ 8 GB) o vigilante liviano; pendrives al enchufarlos; cuarentena; análisis semanal | ClamAV (`clamd`, `clamonacc`, `clamscan`) |
| Navegación protegida | Phishing, malware y estafas bloqueados por DNS, en todos los programas | `systemd-resolved` + Quad9 con DNS-over-TLS |
| Endurecimiento | Ajustes del kernel, LLMNR apagado, AppArmor | sysctl, resolved, AppArmor |
| Integridad | Ningún programa del sistema cambió fuera de una actualización | `pacman -Qkk` semanal |
| Puntaje | Índice de endurecimiento | Lynis |
| Ventana y avisos | Estado general, una tarjeta por área, historial, notificaciones | `nandios-seguridad`, `nandios-security-watch` |

## Firewall

- **firewalld** reemplaza a ufw. ufw venía instalado pero **nunca estuvo
  activo** (`ENABLED=no`): hasta `nandios-security` las PCs no tenían firewall.
- Zonas propias (`/usr/lib/firewalld/zones/`):
  - `nandios-privada` (casa/trabajo): `dhcpv6-client`, `mdns`, `ipp-client`,
    `samba-client`, `kdeconnect` (Mi celular), `nandios-airplay` (UxPlay: TCP
    7000-7001 y 7100, UDP 6000-6001 y 7011) y `nandios-localsend` (53317).
  - `nandios-publica`: solo `dhcpv6-client`. Es la **zona por defecto**: lo que
    no se clasificó, falla del lado seguro.
- **Cada red se clasifica sola** la primera vez que conecta
  (`/usr/lib/NetworkManager/dispatcher.d/90-nandios-zone` →
  `nandios-security-helper zone-auto`): Wi-Fi abierta (sin contraseña u OWE)
  → pública; Wi-Fi con contraseña o cable → privada. Se guarda en la conexión
  (`connection.zone`) y no se vuelve a tocar: lo que la persona eligió en la
  ventana manda.
- `LogDenied=unicast`: los intentos rechazados quedan en el journal del kernel;
  la ventana cuenta los de las últimas 24 h.

## Antivirus

- **Configuración propia** en `/usr/share/nandios-security/` (`clamd.conf`,
  `freshclam.conf`): los archivos de Arch en `/etc/clamav` no se tocan.
- **Firmas:** `nandios-freshclam.service`, cada 2 h. La primera descarga
  (~300 MB) tarda unos minutos después del primer arranque.
- **Modo según la RAM** (`nandios-security-helper apply-mode`, al arrancar y
  cuando cambian las firmas vía `nandios-security-engine.path`):
  - **Tiempo real** con 8 GB o más (`MemTotal` ≥ 7 GiB): `nandios-clamd`
    (corre como `clamav`, ~1 GB de RAM) + `nandios-clamonacc` sobre
    Descargas, Escritorio y Documentos de cada usuario, `/run/media`
    (pendrives) y `/tmp`. Lo detectado va a
    `/var/lib/nandios-security/cuarentena` (solo root) y, por `VirusEvent`,
    al historial.
  - **Liviano** con menos RAM (`/run/nandios-security-mode = light`): el
    vigilante del usuario (`nandios-security-watch`) analiza con `clamscan` lo
    que termina de llegar a Descargas y Escritorio. Cuarentena en
    `~/.local/share/nandios-security/cuarentena`.
  - Forzar: `nandios-security-helper realtime on|off|auto`
    (`/etc/nandios/security.conf`).
- **Pendrives:** en los dos modos se analizan al enchufarlos, con aviso
  "Analizando el pendrive…" y resultado.
- **Semanal:** `nandios-security-audit.timer` (miércoles 13:00 ± 2 h,
  persistente) analiza `/home` salteando cachés, Steam, juegos y papelera.

Probado en la VM 900 (8 GB, tiempo real) con el archivo de prueba **EICAR**
creado en Descargas como `factura-pendiente.exe`: detectado en menos de 5 s,
movido a la cuarentena y anotado en el historial ("Amenaza bloqueada:
«factura-pendiente.exe» tenía Eicar-Test-Signature").

Modo liviano probado en la misma VM forzándolo (`realtime off`): el EICAR
creado en Descargas como `cupon-descuento.pdf.exe` terminó en
`~/.local/share/nandios-security/cuarentena` y en el historial en **alrededor
de un minuto** (clamscan carga las firmas en cada análisis: es el costo de no
ocupar ~1 GB de RAM todo el tiempo).

Errores encontrados y corregidos en la VM:

| Síntoma | Causa | Arreglo |
|---|---|---|
| `freshclam`: "usuario inválido clamav" | El hook de pacman que crea usuarios corre después del `.install` | `systemd-sysusers` al principio del `.install` |
| El motor no arrancaba cuando llegaban las firmas | Nada lo volvía a lanzar | `nandios-security-engine.path` |
| `clamd`: "socket could not be bound: Permission denied", reinicio en bucle (30 s de CPU cada vez) | `clamd` pasa a `clamav` antes de crear el socket en una carpeta de root | Servicio con `User=clamav` (dueño de `/run/nandios-security`), `RestartSec=60` |
| `clamonacc` no vigilaba `/tmp` y llenó un log de 300 MB | `/tmp` era la carpeta temporal de `clamd` | `TemporaryDirectory /var/tmp`; mensajes al journal |

### Consumo de procesador (1.2.3)

La revisión semanal calentaba la PC: `clamdscan --multiscan` ponía a `clamd` a
usar varios núcleos (la prioridad baja del servicio de revisión no alcanza a
`clamd`, que es quien escanea). Ahora:

- `nandios-clamd`: `CPUQuota=150%`, `CPUWeight=20`, `Nice=10`, `MaxThreads 2`.
- La revisión semanal analiza de a un archivo y tiene `CPUQuota=100%`.

Se analiza lo mismo que antes; la revisión semanal tarda más.

## Navegación protegida

- `/etc/systemd/resolved.conf.d/50-nandios-quad9.conf` (copiado desde
  `/usr/share/nandios-security/`): Quad9 (`9.9.9.9`, `149.112.112.112` y sus
  IPv6) con `DNSOverTLS=opportunistic` y `Domains=~.`. *Opportunistic*: si una
  red bloquea el puerto 853, sigue usando Quad9 sin cifrar en vez de dejar sin
  internet; los portales cautivos siguen funcionando.
- `/etc/resolv.conf` → `stub-resolv.conf` de `systemd-resolved`;
  NetworkManager lo detecta solo.
- Apagar (empresas con DNS propio): botón en la ventana →
  `nandios-security-helper dns off`. Queda anotado en
  `/etc/nandios/security.conf` y las actualizaciones no lo vuelven a prender.

## Endurecimiento

- `/usr/lib/sysctl.d/90-nandios-security.conf`: `kptr_restrict=2`,
  `dmesg_restrict=1`, `ptrace_scope=1`, `suid_dumpable=0`,
  `protected_fifos/regular=2`, sin redirecciones ICMP ni source routing,
  `tcp_syncookies`, `tcp_rfc1337`, `icmp_echo_ignore_broadcasts`.
- `/usr/lib/systemd/resolved.conf.d/40-nandios-resolved.conf`: **LLMNR
  apagado** (envenenamiento de nombres en redes locales, vector clásico de
  robo de credenciales) y el mDNS de resolved apagado (chocaba con Avahi).
- **AppArmor:** `apparmor.service` habilitado y
  `GRUB_CMDLINE_LINUX="lsm=landlock,lockdown,yama,integrity,apparmor,bpf"`
  (no `_DEFAULT`, que el instalador reescribe). Se activa en el próximo
  arranque; la ventana lo dice y ofrece *Reiniciar ahora*.
- Cuenta: `pam_faillock` de Arch (3 intentos, 10 minutos de bloqueo).

## Revisión semanal (`nandios-security-audit`)

Prioridad mínima (`Nice=19`, IO y CPU *idle*). Resultados en
`/var/lib/nandios-security/state`; mientras corre, `running` dice la etapa y
la ventana muestra una barra.

1. Antivirus de `/home` (`clamdscan --fdpass` si el motor corre, si no
   `clamscan`).
2. **Integridad:** `pacman -Qkk` y se cuentan los archivos de `/usr` y `/boot`
   cuyo checksum, tamaño o enlace no coincide (los de configuración, que la
   gente edita, pacman ya los saltea). Si hay alguno: aviso urgente y la
   ventana en rojo con "pedí asistencia técnica".
3. **Lynis** (`--quick`): puntaje de endurecimiento sobre 100.

## Ventana `nandios-seguridad`

- Estado general: verde "Tu PC está protegida", ámbar "Hay algo para
  revisar" (nombra qué) o rojo "Tu PC necesita atención".
- Botones *Revisar ahora* (la revisión semanal ya) y *Analizar Descargas y
  Escritorio*.
- Tarjetas: **Antivirus** (modo, firmas, último análisis, cuarentena),
  **Firewall y redes** (cada red con su tipo y el botón para cambiarlo,
  bloqueos 24 h), **Navegación protegida** (activar/desactivar),
  **Protección del sistema** (AppArmor, ajustes, integridad, puntaje),
  **Cuenta y acceso** (bloqueo de pantalla con botón para activarlo, inicio
  sin contraseña, faillock, acceso remoto, cifrado del disco) y
  **Actualizaciones y copias** (NandiOS Update, copias, instantáneas).
- **Historial de protección**: lo último que hizo, en palabras
  ("Amenaza bloqueada…", "Pendrive «X» analizado: limpio", "Red «Y»: pública").
- **Cuarentena**: lista de archivos; *Eliminar* o *Restaurar* (a Descargas,
  con advertencia).
- Cambios con polkit `org.nandios.security` (contraseña una vez, recordada
  unos minutos).

## Avisos (`nandios-security-watch`, servicio de usuario)

Lee `/var/lib/nandios-security/events.log` y avisa: amenaza bloqueada
(urgente), archivos del sistema cambiados (urgente), red clasificada. Cada
aviso tiene *Abrir Seguridad*.

## Archivos y estado

| Ruta | Qué |
|---|---|
| `/etc/nandios/security.conf` | Elecciones de la persona (`dns`, `realtime`) |
| `/var/lib/nandios-security/events.log` | Historial (root:clamav 664) |
| `/var/lib/nandios-security/state` | Resultado de la revisión semanal |
| `/var/lib/nandios-security/cuarentena/` | Cuarentena del motor (root 700) |
| `~/.local/share/nandios-security/cuarentena/` | Cuarentena del modo liviano |
| `/run/nandios-security-mode` | `realtime` o `light` |

## Probar

```bash
nandios-seguridad                                          # la ventana
systemctl status nandios-clamd nandios-clamonacc           # tiempo real
firewall-cmd --get-active-zones                            # zonas
resolvectl status | head                                   # Quad9 + DoT
cat /sys/kernel/security/lsm                               # apparmor (tras reiniciar)
# EICAR en Descargas: debe desaparecer a la cuarentena en segundos
echo 'WDVPIVAlQEFQWzRcUFpYNTQoUF4pN0NDKTd9JEVJQ0FSLVNUQU5EQVJELUFOVElWSVJVUy1URVNULUZJTEUhJEgrSCo=' \
  | base64 -d > ~/Descargas/prueba.exe
```

## VPN en Wi-Fi públicas: Cloudflare WARP (`nandios-security` 1.1.0)

"Una VPN gratuita que te protege cuando el Wi-Fi es público": en bares,
aeropuertos u hoteles todo lo que se hace en internet viaja cifrado; en casa o
en el trabajo no hace falta y se apaga sola.

**No se redistribuye.** La licencia de WARP es personal e intransferible y no
autoriza a terceros a distribuirla. NandiOS **no la trae**: se activa en
*Seguridad de NandiOS → VPN en Wi-Fi públicas → Activar la VPN*, la persona
**acepta los términos de Cloudflare** (casilla obligatoria, con enlaces a
términos y privacidad) y la PC la baja **directo de Cloudflare**.

`/usr/lib/nandios/nandios-warp`:

- **Descarga verificada, como `apt`:** la clave pública de Cloudflare debe
  tener la huella fijada `C068A2B5771775193CBE1F2F6E2DD2174FA1C3BA`; el
  `InRelease` del repositorio (`pkg.cloudflareclient.com`, suite `noble`)
  tiene que estar firmado por ella (`gpgv`); el índice `Packages` debe coincidir
  con el SHA256 que lista `InRelease`, y el `.deb` con el de `Packages`. Si algo
  no coincide, no se instala nada.
- Instala **solo el servicio y el comando** (`warp-svc`, `warp-cli`, sin la
  interfaz gráfica de Cloudflare) como **paquete local de pacman**
  `cloudflare-warp`, armado en la PC: se lista, se actualiza y se quita como
  cualquier programa (y "Restablecer esta PC" lo quita).
- Registro gratuito sin cuenta (`warp-cli registration new`), modo `warp`, y
  **filtro de malware de Cloudflare** en su DNS (`dns families malware`). En
  la práctica el DNS sigue pasando por Quad9 (systemd-resolved): la navegación
  protegida se mantiene con la VPN prendida.
- **Automática según la red:** el despachador de NetworkManager
  (`90-nandios-zone`) y el cambio de tipo de red llaman a `nandios-warp apply`:
  conectada si hay alguna red **pública** activa, desconectada si no.
- **Regla: la VPN nunca deja a la persona sin internet.** Al conectar verifica
  que haya internet; si no, reintenta una vez y si sigue sin andar desconecta
  y avisa "La VPN no funciona en esta red: seguís conectado a internet sin
  VPN". Al desconectar verifica que vuelva internet; si no, borra las rutas y
  el cortafuegos de bloqueo que WARP pudiera haber dejado
  (`table inet cloudflare-warp`) y, último recurso, reinicia el servicio.
  Antes de reaplicar una red (cambio de zona) la VPN se pausa. Un `flock` evita
  dos cambios a la vez.
- **Se actualiza sola** en la revisión semanal (`nandios-warp update`, misma
  verificación).

Errores encontrados en la VM y corregidos:

| Síntoma | Causa | Arreglo |
|---|---|---|
| Tras pasar la red a privada, sin internet | Reaplicar la red con WARP conectado dejaba rutas y el cortafuegos de bloqueo de WARP (`policy drop`) | Pausar la VPN antes de reaplicar; desconexión que verifica internet y limpia |
| La segunda conexión fallaba ("set IPv6 address: File exists") y la PC quedaba bloqueada mientras WARP reintentaba | **NetworkManager administraba la interfaz `CloudflareWARP`** y le conservaba las direcciones | `/usr/lib/NetworkManager/conf.d/90-nandios-warp.conf`: `unmanaged-devices=interface-name:CloudflareWARP`; antes de conectar se borra cualquier resto |

Probado en la VM 900: tres ciclos conectar/desconectar y dos ciclos
pública/privada seguidos, siempre con internet (`warp=on` en pública,
`warp=off` en privada); quitar e instalar de nuevo desde la ventana.

**Con otra VPN (1.2.2):** si hay una VPN de NetworkManager activa (WireGuard,
OpenVPN) WARP se desconecta y no se prende sola; el escudo junto al reloj
(`docs/29-vpn.md`) maneja las dos.

**Uso:** NandiOS es una distribución gratuita para el público (uso
personal), que es justamente el uso que permite WARP gratis. Si algún día se
instala en empresas, ahí corresponde Cloudflare Zero Trust (gratis hasta 50
usuarios, mismo cliente) o una VPN propia de NANDI.

## Omitir una alerta (`nandios-security` 1.1.1)

Cada tarjeta en ámbar o rojo tiene **"Omitir esta alerta"** (por ejemplo, la
persona decide no hacer copias). La tarjeta queda en gris ("· alerta
omitida", con **"Volver a avisarme"**) y deja de contar arriba: si no queda
nada pendiente, el estado general dice **"Todo en orden"** ("Omitiste N
avisos: los ves en gris en su tarjeta").

- Lo que se omite es **ese problema**, no la tarjeta: cada aviso tiene un
  identificador (`backup-none`, `update-error`, `autolock-off`, `autologin`,
  `ssh-on`, `dns-off`, `fw-off`, `sigs-old`, `apparmor-reboot`,
  `vuln-fixable`, `integrity-N`…) y la firma omitida es tarjeta + sus
  identificadores. **Un problema distinto en la misma tarjeta vuelve a
  avisar.** Probado: copias omitidas → "Todo en orden"; aparece una falla de
  actualización → "Hay algo para revisar".
- Si el problema se resuelve, la omisión se olvida: si vuelve a pasar, avisa.
- Las alertas **rojas** piden confirmación ("es importante para la
  seguridad de tu PC. ¿Omitirla igual?").
- Se guarda por usuario en `~/.config/nandios-seguridad-omitidas.json`.

## "¿Es una red de confianza?" (`nandios-security` 1.2.0)

La primera vez que se conecta a **cada Wi-Fi nueva**, aparece una sola vez el
cartel *Red Wi-Fi nueva* (`nandios-red-confianza`): "Tocá **Sí** solo si es la
red de tu casa, de un familiar o un amigo, o de tu trabajo. Si es la Wi-Fi de
un bar, un aeropuerto, un hotel o cualquier lugar público, tocá **No**", con
lo que cambia cada respuesta. En redes sin contraseña agrega "casi seguro es
pública".

- **Mientras no conteste, la Wi-Fi es pública** (lo seguro): `zone-auto` ya no
  supone "con contraseña = privada" para Wi-Fi. Con cable sigue siendo privada
  y no pregunta.
- La pregunta sale una sola vez porque `zone-auto` solo actúa cuando la
  conexión todavía no tiene zona; anota un evento `network-ask` y el vigilante
  del usuario abre el cartel. Si se cierra sin contestar, queda pública (se
  cambia en Seguridad).
- **Contestar no pide contraseña:** `pkexec nandios-network-trust UUID
  privada|publica` con su propia acción de polkit
  (`org.nandios.network-trust`, `allow_active=yes`), que solo cambia la zona
  de una conexión existente.
- El foco empieza en "No, es pública" (la respuesta segura) y Enter activa el
  botón enfocado.

Probado en la VM: "No" → pública y la VPN se prendió sola (`warp=on`); "Sí" →
privada y la VPN se apagó (`warp=off`). Sin contraseña en los dos casos.

## Red que bloquea Quad9 (`nandios-security` 1.2.1)

Con "Navegación protegida" todas las consultas DNS van a Quad9
(`Domains=~.`). Hay redes (oficinas, escuelas, redes con proxy) que solo
dejan usar su propio DNS: ahí **no resolvía nada** y, por ejemplo, el
instalador no podía bajar paquetes.

- `91-nandios-dns-guard` (dispatcher de NetworkManager, en cada conexión o
  cambio de red) le pregunta directamente a Quad9 (9.9.9.9 y
  149.112.112.112, UDP 53). Si no contesta, crea
  `/run/systemd/resolved.conf.d/99-nandios-dns-fallback.conf` (`DNS=` y
  `Domains=` vacíos) y reinicia `systemd-resolved`: **se usa el DNS de la
  red**. Cuando Quad9 vuelve a contestar, lo borra. Está en `/run`, así que
  desaparece al reiniciar.
- *Seguridad de NandiOS* muestra "Navegación protegida: **En pausa en esta
  red**" con la explicación.
- Al activar la protección desde la app, se hace la misma prueba en el acto.
- También funciona en la sesión en vivo (la ISO trae el paquete).
