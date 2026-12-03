# 25 · Avisos en criollo y Probar cámara y micrófono (`nandios-tools` 1.5.0)

## Avisos en criollo (`nandios-avisos`)

Servicio de usuario (`nandios-avisos.service`, habilitado para todos con
`systemctl --global`). Cada 2 minutos mira lo que hace "andar mal" una PC y
avisa **antes** de que sea una llamada al soporte: en palabras simples y con
un botón que lo resuelve. Espera 90 s después de iniciar sesión (sin avisos
durante el arranque). Cada aviso tiene un tiempo de silencio
(`~/.local/state/nandios/avisos.json`) para no ser pesado.

| Aviso | Cuándo | Silencio | Botón |
|---|---|---|---|
| Te queda poco espacio en el disco | < 10 % o < 5 GB libres (en `/home` y `/`, una vez por sistema de archivos) | 1 día | *Liberar espacio* → Mi PC anda mal |
| Casi no queda espacio (urgente) | < 3 % o < 1 GB | 6 h | *Liberar espacio* |
| La PC está lenta porque hay muchas cosas abiertas | Memoria disponible < 10 % **y** swap > 50 %, dos veces seguidas (4 min). Nombra el programa **del usuario** que más ocupa ("Google Chrome") | 2 h | *Ver qué ocupa* → Mission Center |
| Tu PC está muy caliente (urgente) | ≥ 90 °C (zonas térmicas de CPU o hwmon `coretemp`/`k10temp`) dos veces seguidas | 6 h | — (rejillas tapadas, polvo) |
| **Tu disco está fallando** (urgente) | udisks2: `SmartFailing` (SATA) o `SmartCriticalWarning` (NVMe). Cada 6 h, como usuario, por D-Bus | 1 día | *Hacer una copia ya* → Copias |
| La batería ya no carga como nueva | Capacidad < 60 % de la original | 30 días | — |
| Hace mucho que no se hace una copia | Copias configuradas y la última hace > 14 días | 3 días | *Copias de seguridad* |

El aviso de espacio de Plasma (`freespacenotifier`, más técnico y sin botón
que libere espacio) se apaga en `/etc/xdg/kded6rc`. Los avisos de seguridad
y de actualizaciones siguen en `nandios-security-watch` y
`nandios-update-notify`.

Probado en la VM 900 llamando cada revisión: sin alarmas con la VM normal;
con disco casi lleno y 95 °C simulados aparecen "Casi no queda espacio en el
disco" (con *Liberar espacio*) y "Tu PC está muy caliente (95 °C)". udisks
devolvió los tres discos virtuales.

## Probar cámara y micrófono (`nandios-camara`)

La mitad de las llamadas al soporte son "no me ven" o "no me escuchan". Una
ventana (Qt Multimedia) para probar todo antes de una videollamada:

- **Cámara:** lista de cámaras y la imagen en vivo. Sin cámara: qué revisar
  (enchufarla, la tapita, la tecla con el dibujo de una cámara). Si no
  enciende: otro programa la está usando (Zoom, Meet…).
- **Micrófono:** barra que se mueve con la voz; si no se mueve en 6 s, dice
  qué revisar (silenciado, elegir otro). **Grabar 5 segundos y escucharme**.
  *Usar siempre este* → `pactl set-default-source`.
- **Parlantes o auriculares:** sonido de prueba y qué hacer si no se escucha
  (volumen, silencio, salida HDMI del monitor). *Usar siempre este* →
  `pactl set-default-sink`.
- Si no hay ningún dispositivo de un tipo, se esconden la lista vacía y los
  botones que no sirven, y queda solo la explicación.

En la Bienvenida: tarjeta *Cámara y micrófono* y capítulo *Videollamadas* en
la guía. Dependencias: `qt6-multimedia`, `qt6-multimedia-ffmpeg`.

Probado en la VM 900 (sin cámara, micrófono ni parlantes): muestra las tres
explicaciones. Falta probar con una cámara y un micrófono reales.

## Sesión en vivo (`nandios-tools` 1.6.4)

En la ISO en vivo el "disco" es una capa chica en memoria y salía "Casi no
queda espacio en el disco" mientras se instalaba. `nandios-avisos` no hace
nada si existe `/run/archiso` (solo corre en NandiOS instalado).
