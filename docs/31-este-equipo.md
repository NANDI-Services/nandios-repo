# 31 · Este equipo (`nandios-tools` 1.11.0, `nandios-equipo-kio` 1.0.0)

Pedido: que el explorador se parezca al de Windows, con **letras de unidad**,
que **abra mostrando las unidades** y que el panel izquierdo tenga un ícono
propio para cada lugar.

## Qué se hizo

Todo pasa dentro de **Dolphin** (copiar, mover, borrar: un programa probado).

- **`equipo:/`** (`nandios-equipo-kio`): vista *Este equipo* dentro de Dolphin,
  un elemento por unidad con letra y espacio libre. Es la carpeta de inicio de
  Dolphin; `Win+E`, el escritorio y el menú abren lo mismo.
- **Panel lateral**: *Este equipo* arriba, íconos propios
  (`nandios-lugar-*.svg`: casa, monitor, hoja, flecha, nota, paisaje, película,
  red, papelera, disco) y cada disco interno como `Nombre (X:)`. Las carpetas
  en la vista de archivos no cambian.
- **Vista de detalles** por defecto (nombre, tamaño, fecha).

Reemplaza a la ventana aparte *Este equipo* de la 1.10.

### Cómo está armado

`nandios-equipo` (Python) es el único que sabe de letras: `--listar` devuelve
las unidades en JSON y `--montar <uuid>` monta una. El complemento de KIO
(`equipo.cpp`, compilado con `moc` + `g++`) solo muestra esa lista. Una unidad
montada apunta a su carpeta real (`file://`); una sin montar, a
`equipo:/<uuid>`, que la monta y redirige.

## Las letras

Linux no tiene letras de unidad: son **solo nombres**. Las rutas no cambian y la
barra de direcciones nunca muestra `D:\`.

- `C:` es el disco donde está NandiOS.
- Los demás toman la siguiente letra libre (primero los internos) y la
  **conservan** por UUID (`~/.local/state/nandios/letras.json`).
- No se muestran EFI, swap, recuperación de Windows, "Reservado para el
  sistema" ni particiones internas de menos de 1 GB.

## Lo del usuario se respeta

Los cambios al panel (íconos, *Este equipo*), al inicio de Dolphin, a `Win+E` y
a la vista se aplican **una sola vez**. Si ya había elegido otra carpeta de
inicio o una vista global en Dolphin, no se tocan. Dolphin ya no reabre las
carpetas de la última vez: abre en *Este equipo*.

## Límites conocidos

- Los USB figuran con letra en *Este equipo*, pero en el panel lateral con su
  nombre, sin letra; se expulsan desde ahí (clic derecho).
- El orden en *Este equipo* es por nombre, no por letra.
- El panel y el inicio se actualizan al iniciar sesión.

## Para probar después de actualizar

1. Actualizar, **cerrar sesión y volver a entrar**.
2. Abrir *Archivos* (o `Win+E`): muestra las unidades.
3. Revisar los íconos del panel izquierdo.
4. Enchufar un pendrive: aparece en *Este equipo* con letra y se abre.
