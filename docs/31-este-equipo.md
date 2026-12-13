# 31 · Este equipo (`nandios-tools` 1.12.1, `nandios-equipo-kio` 1.1.0)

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

## Íconos, herramientas y red (1.12.0)

Como «Este equipo» de Windows: íconos grandes en tres grupos.

- **Discos y unidades** (arriba): discos y USB, con letra y espacio libre.
- **Ubicaciones de red** (abajo): unidades de red y computadoras encontradas.
  Clic en una computadora muestra sus carpetas compartidas.
- **Utilidades** (al final): *Agregar unidad de red*, *Programas*, *Impresoras*
  y *Configuración* (los `.desktop` normales; para sumar otra, `drives()`).

Los grupos se ordenan por su nombre: al renombrar uno, cuidar ese orden.
La vista se aplica al iniciar sesión y al abrir *Este equipo*; si Dolphin ya
estaba abierto, hay que cerrarlo y abrirlo.

La vista en íconos es solo de `equipo:/`; las carpetas siguen en detalle. Para
eso Dolphin pasa a recordar la vista de cada carpeta (`GlobalViewProps=false`,
una sola vez).

### Unidades de red (`nandios-red`)

1. Busca computadoras: las que se anuncian (Avahi: NAS, Linux, Mac) y, como las
   PC con Windows no se anuncian, prueba el puerto 445 en la red local (hasta
   254 direcciones). **No busca solo en redes marcadas como públicas**; el botón
   *Buscar de nuevo* sí.
2. Muestra sus carpetas (`smbclient`), pidiendo usuario y contraseña si hace
   falta. La contraseña no se guarda acá.
3. Al agregar, queda con letra desde `Z:` hacia abajo, en *Este equipo* y en el
   panel lateral. *Quitar* está en la misma ventana.

Es una dirección `smb://` que abre Dolphin, no un montaje del sistema: la
primera vez puede pedir la contraseña (marcar «Recordar»). Los programas que no
son de KDE entran por `kio-fuse`. Compartir carpetas **de esta PC** todavía no
está.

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
- Dentro de cada grupo el orden es por nombre, no por letra.
- El panel y el inicio se actualizan al iniciar sesión.

## Para probar después de actualizar

1. Actualizar, **cerrar sesión y volver a entrar**.
2. Abrir *Archivos* (o `Win+E`): muestra los tres grupos en íconos.
5. Agregar una unidad de red, abrirla y quitarla.
3. Revisar los íconos del panel izquierdo.
4. Enchufar un pendrive: aparece en *Este equipo* con letra y se abre.
