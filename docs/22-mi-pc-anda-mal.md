# 22 · Mi PC anda mal (`nandios-ayuda`)

Diagnóstico y reparación de un clic, en el menú y en la Bienvenida
("¿Algo no anda?"). Pensado para la persona que hoy llamaría al técnico, y para
que, si igual hace falta, el técnico de NANDI entre sabiendo qué pasa.

## Qué revisa

| Revisión | Problema | Arreglo |
|---|---|---|
| Espacio en disco (`/` y la carpeta personal) | > 80 % aviso, > 92 % grave | `cleanup`: caché de pacman (`paccache -rk1 -ruk0`), registros a 200 MB, runtimes de Flatpak sin usar, deja las 6 instantáneas de actualización más nuevas; y miniaturas del usuario |
| Internet | sin conexión, portal cautivo, DNS que no resuelve | `network`: reinicia NetworkManager |

> Internet: NetworkManager responde *unknown* si no tiene verificación de conectividad (Arch la trae apagada). NandiOS la activa (`nandios-defaults`: `/usr/lib/NetworkManager/conf.d/20-nandios-connectivity.conf`, contra `ping.archlinux.org`), y si igual no sabe, la revisión prueba conectarse de verdad. Antes marcaba "sin internet" en una PC conectada (pasó en la prueba).

| Actualizaciones | error, reinicio pendiente, > 2 semanas sin actualizar | *Abrir NandiOS Update* |
| Instalación de programas trabada | bloqueo de pacman sin pacman corriendo | `unlock` |
| Servicios del sistema | unidades en `failed` | `restart-failed` |
| Sonido | sin salida, silenciado, volumen en 0 | reinicia PipeWire/WirePlumber, quita el silencio, volumen al 50 % |
| Impresoras (si hay) | en pausa | `printers`: reinicia CUPS, las reactiva |
| Fecha y hora | sin sincronizar | `time`: NTP activado |
| Memoria | < 10 % disponible | informa las 3 apps que más usan |
| Batería (notebooks) | < 60 % de la capacidad original | informa |

**Arreglar todo** corre todos los arreglos posibles; los de administrador van
juntos en una sola llamada a `/usr/lib/nandios/nandios-fix` (polkit
`org.nandios.fix`: pide la contraseña una vez y la recuerda unos minutos). El
ayudante solo acepta su lista fija de acciones.

## Informe para soporte

*Generar informe* guarda `informe-nandios-AAAAMMDD-HHMM.txt` en el escritorio:
resultado de la revisión, versión de NandiOS, kernel, CPU, placa de video, RAM,
discos, servicios con fallas, estado y registro de NandiOS Update, últimas
operaciones de pacman y errores del arranque actual. **No incluye archivos
personales.** Al lado: *Pedir asistencia en nandi.com.ar* (servicio
arancelado) y *Abrir RustDesk*.
