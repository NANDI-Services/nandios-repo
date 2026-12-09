# 27 · Tienda de apps: KDE Discover

> **Reemplazada (2026-12-09):** `nandios-tienda.desktop` ahora abre el
> [Centro de Programas](30-centro-de-programas.md) y `nandios-defaults` 1.6.0 ya
> no depende de Discover. Lo de abajo es el historial de la etapa Discover.

Pedido: "la tienda no es muy intuitiva… ¿existe una tienda con categorías,
parecida a Play Store?". UniGetUI es una herramienta técnica (listas, gestores
de paquetes, columnas). Decisión (2026-12-03): **KDE Discover** como "Tienda
de apps", **solo con Flathub**; UniGetUI queda instalada **para técnicos**.

## Qué ve la persona

Inicio con **Más popular** y **Selección del editor**, **categorías**
(Juegos, Internet, Multimedia, Oficina, Educación, Gráficos…), ficha de cada
app con capturas, descripción, **reseñas con estrellas** y *Instalar*. Nativa
de KDE: toma los colores de NandiOS. **Instalar no pide contraseña**: la regla
de polkit de Flatpak lo permite a los administradores (grupo `wheel`) sentados
frente a la PC, como en un celular.

## Configuración

- `nandios-defaults` 1.4.9 depende de `discover` y `flatpak-kcm` (permisos de
  cada app en su ficha).
- **Nunca `packagekit-qt6`**: es el módulo de Discover para los paquetes de
  Arch, "no recomendado" por Arch (puede dejar el sistema a medio actualizar).
  Sin él, Discover solo maneja Flathub. Las actualizaciones del sistema y de
  Flathub las hace NandiOS Update.
- `/etc/xdg/PlasmaDiscoverUpdates`: el aviso de actualizaciones de Discover
  apagado (`RequiredNotificationInterval=-1`): NandiOS Update ya avisa.
- `/usr/share/applications/nandios-tienda.desktop`: **"Tienda de apps"**
  (abre `plasma-discover`), con palabras clave (tienda, play, instalar…).

## Dónde aparece

| Lugar | Usuarios nuevos | Usuarios que ya tenían UniGetUI |
|---|---|---|
| Escritorio | Ícono "Tienda de apps" (`nandios-desktop-setup`) | `swap_store`, una vez: se borra el ícono de UniGetUI y se pone el de la Tienda |
| Barra de tareas | Anclada (layout) | `swap_store` reemplaza el anclado en el mismo lugar |
| Menú de inicio (Fijadas) | Favorito (layout) | `nandios-menu` 1.0.2 (`storeSwapped`) reemplaza la tarjeta en el mismo lugar |
| Bienvenida, guía, ayudante de `.exe` | "Abrir la tienda" → Discover | igual |

UniGetUI sigue en el menú si se la busca por nombre.
