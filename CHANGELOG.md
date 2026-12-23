# Cambios

Las versiones siguen [SemVer](docs/35-versiones.md): `1.0.0-beta.1` →
`1.0.0` → `1.0.1` (arreglos) → `1.1.0` (cosas nuevas) → `2.0.0` (cambios grandes).
Lo que se une a `main` llega a las PCs enseguida; cada versión es un punto
marcado con su etiqueta.

## Sin publicar

- Corregido: «Un disco no abre» podía dar por bueno un disco marcado como sucio, o dejarlo
  montado al revisarlo y después no repararlo. Ahora avisa que puede demorar y que puede
  volver a pedir la contraseña.
- «Mi PC anda mal» ofrece «Revisar el disco» cuando un disco no abre.
- Nuevo: «Un disco no abre» arregla los discos y pendrives que dejaron de abrir
  después de un corte de luz. Revisa sin tocar nada, explica qué pasó y repara con un clic.

## 1.0.0-beta.1 (diciembre de 2026)

Primera versión pública.

- NandiOS Update pide reiniciar solo cuando una actualización lo necesita
  (núcleo, sistema, video, escritorio, códigos Alt), no en todas.
- La versión de NandiOS se ve en «Acerca de este sistema» y en NandiOS Update.

- Corregido: la instalación quedaba sin la carpeta personal montada y no se
  podía entrar al escritorio (ISO del 16/12; hay que instalar con una ISO
  posterior).
- El instalador deja el teclado latinoamericano, no el de España.
- «Mis VPN» ya no dice que encontró un WireGuard anterior en una PC nueva.
- El ícono del Centro de control junto al reloj ahora arranca.
- Códigos Alt como en Windows (Alt + 164 = ñ) para teclados sin ñ.
- Double Commander, explorador de archivos con dos paneles, entre los
  Recomendados del Centro de Programas, con su descripción en español.
- El antivirus usa menos procesador y no calienta la PC (la revisión
  semanal tarda más).

- "Quitar todo" borra solo la carpeta de quien lo pide.
- Una copia de seguridad con errores ya no reemplaza a las buenas.
- El instalador no trae "borrar disco" marcado y actualiza antes de instalar.
- Apagar durante una actualización queda frenado.
- Solo los administradores actualizan o permiten soporte sin contraseña.
- Las versiones nuevas de terceros se aprueban a mano y se prueban antes de
  publicarse.
