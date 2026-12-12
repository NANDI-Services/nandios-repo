# 31 · Este equipo (`nandios-tools` 1.10.0, `nandios-branding` 1.6.0)

Pedido: que el explorador se parezca al de Windows, con **letras de unidad**.

## Qué se hizo (y qué no)

Se sigue usando **Dolphin** para todo el trabajo con archivos (copiar, mover,
borrar): es un programa probado y un error ahí cuesta archivos. Encima se suma:

- **Este equipo** (`nandios-equipo`): carpetas (Escritorio, Descargas,
  Documentos, Imágenes, Música, Videos) y *Discos y unidades* con letra, barra
  de espacio usado, **Abrir** y, en los USB, **Expulsar**. Se abre con
  **Win+E**, desde el ícono del escritorio o desde el menú.
- **Panel lateral de Dolphin**: cada disco interno montado figura como
  `Nombre (X:)` en lugar de la entrada del dispositivo.
- **Vista de detalles** por defecto (nombre, tamaño, fecha).

## Las letras

Linux no tiene letras de unidad: son **solo nombres**. Las rutas no cambian y la
barra de direcciones nunca muestra `D:\`.

- `C:` es el disco donde está NandiOS.
- Los demás toman la siguiente letra libre (primero los internos) y la
  **conservan** por UUID (`~/.local/state/nandios/letras.json`).
- No se muestran EFI, swap, recuperación de Windows, "Reservado para el
  sistema" ni particiones internas de menos de 1 GB.

## Lo del usuario se respeta

Los cambios al panel, a `Win+E` y a la vista se aplican **una sola vez**: si
después la persona los cambia, quedan como los dejó. Si ya había elegido una
vista global en Dolphin, no se toca.

## Límites conocidos

- Los USB tienen letra en *Este equipo*, pero en el panel de Dolphin figuran
  con su nombre, sin letra.
- El panel se actualiza al iniciar sesión o al abrir *Este equipo*.
- El ícono anclado "Archivos" de la barra sigue abriendo Dolphin.
- El acceso en los favoritos del menú de inicio llega solo a usuarios nuevos.

## Para probar después de actualizar

1. Actualizar y **cerrar sesión y volver a entrar**.
2. `Win+E` abre *Este equipo*.
3. Enchufar un pendrive: aparece con letra; *Abrir* y *Expulsar* funcionan.
