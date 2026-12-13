# 33 · Compartir carpetas y comodidades (`nandios-tools` 1.13.0, `nandi-welcome` 1.9.0)

## Compartir una carpeta (`nandios-compartir`)

Desde *Este equipo → Utilidades*, el Centro de control, o clic derecho en una
carpeta → *Compartir esta carpeta…*.

- Entra **solo la persona que la compartió**, con su usuario y la contraseña
  que elige para eso. Sin invitados. SMB2 o superior.
- Por defecto de **solo lectura**; hay que tildar para que puedan modificar.
- El firewall se abre **solo en redes privadas**. Sin carpetas compartidas, se
  apaga el servidor y se cierra el puerto.
- Se puede compartir lo que está dentro de la carpeta personal (no entera, ni
  carpetas ocultas) o en otros discos (`/mnt`, `/run/media`).
- Desde Windows se entra con `\\DIRECCIÓN\Nombre` (la ventana la muestra).
  No aparece sola en «Red» de Windows.
- Si `/etc/samba/smb.conf` ya estaba configurado a mano, no se toca.

La parte de administrador es `nandios-compartir-helper` (polkit
`org.nandios.compartir`): solo `add CARPETA rw|ro` y `remove NOMBRE`. La
contraseña le llega por la entrada estándar, nunca en la línea de comandos.
Archivos: `/etc/samba/smb.conf` y `/etc/samba/nandios-shares.conf`.

## En Configuración básica

- **Modo película o presentación** (`nandi-nomolestar`): frena suspensión,
  apagado de pantalla, bloqueo y avisos mientras está activado.
- **Tamaño** de todo (escala) y, aparte, solo de las letras.
- **Mouse y clics**: un clic o doble clic, velocidad del mouse y del touchpad.
- Accesos a compartir, unidades de red y liberar espacio. El aviso de disco
  casi lleno ya existía (docs/25).
