# Códigos Alt (Alt + 164 = ñ)

Para teclados sin ñ ni acentos. Se mantiene `Alt` izquierdo, se escribe el
número en el **teclado numérico** (con Bloq Num activado) y se suelta `Alt`.

| Código | Sale | Código | Sale |
|---|---|---|---|
| 164 | ñ | 165 | Ñ |
| 160 | á | 130 | é |
| 161 | í | 162 | ó |
| 163 | ú | 129 | ü |
| 168 | ¿ | 173 | ¡ |
| 64 | @ | 0128 | € |

Sin cero adelante se usa la tabla de MS-DOS (CP437); con cero, la de Windows
(CP1252), igual que en Windows.

## Cómo funciona

`nandios-altcodes` es un complemento Lua de **fcitx5**, el método de entrada que
KWin arranca (`/etc/xdg/kwinrc`, `[Wayland] InputMethod`, de `nandios-branding`).
No corre nada como root ni captura el teclado. Cuando hubo un código, la
aplicación no recibe el `Alt` soltado (si no, abriría su menú).

`/etc/xdg/fcitx5/conf/wayland.conf` pone `Allow Overriding System XKB
Settings=False`: sin eso fcitx5 reescribe `~/.config/kxkbrc` y deja el teclado
en US (pasó con 1.0.0-1). Una PC afectada se arregla borrando ese archivo y
volviendo a entrar.

## Límites

- No funciona en la pantalla de inicio de sesión ni en la consola (TTY): no usar
  ñ ni acentos en la contraseña si el teclado no los tiene.
- Solo con teclado numérico y `Alt` izquierdo.
- Sin teclado numérico: elegir la distribución "English (intl., with AltGr dead
  keys)" y usar `AltGr` + `n` = ñ.

Probado en máquina virtual (KDE Wayland, teclado US): Konsole, Chromium y
LibreOffice Writer.
