# Privacidad, licencias y garantía

## Qué datos salen de tu PC

NandiOS no tiene telemetría propia: no le manda a NANDI datos sobre vos ni sobre
lo que hacés. Como cualquier sistema conectado, sí se comunica con estos
servicios, que ven tu dirección IP:

| Servicio | Para qué | Cuándo |
|---|---|---|
| Servidores de Arch Linux y `repo.rettercorp.com` (Cloudflare) | actualizaciones y aviso de pausa | automático, todos los días |
| Flathub | apps y sus actualizaciones | al instalar y actualizar |
| Quad9 | resolver nombres de internet (DNS) | siempre, salvo que lo cambies |
| ClamAV y security.archlinux.org | firmas del antivirus y avisos de seguridad | automático |
| Arch Linux (`ping.archlinux.org`) y servidores de hora | saber si hay internet y la hora | automático |
| geoip.kde.org | adivinar tu zona horaria | solo en el instalador |
| Cloudflare WARP | VPN en redes públicas | solo si la activás y aceptás sus términos |

Cada programa que instales (Chrome, Zoom, Steam, etc.) tiene su propia política
de privacidad. En UniGetUI las estadísticas vienen desactivadas.

## Soporte técnico de NANDI

La asistencia remota es un **servicio arancelado y opcional**. Usa RustDesk, que
solo funciona mientras lo tenés abierto: el técnico ve y maneja tu pantalla
únicamente si vos le pasás tu ID y contraseña. Cerrá el programa para cortar.
La conexión pasa por los servidores de RustDesk. Contacto: https://nandi.com.ar

## Licencias y marcas

NandiOS está basado en Arch Linux y KDE Plasma, y no está afiliado a esos
proyectos. Cada componente conserva su licencia (`/usr/share/licenses/`). El
código propio de NandiOS es [MIT](LICENSE). Cómo pedir el código fuente:
`/usr/share/licenses/nandios/SOURCES.txt` en el sistema, o
https://repo.rettercorp.com/sources/

Windows es marca de Microsoft. Los nombres y logos de sitios y programas son de
sus dueños. NandiOS no está afiliado a ninguno.

## Garantía

NandiOS se entrega **tal como está, sin garantías de ningún tipo**. Es una beta:
hacé una copia de tus archivos antes de instalarla o de actualizar. Nada de esto
limita los derechos que te da la ley como consumidor.
