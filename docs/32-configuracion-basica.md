# 32 · Configuración básica (`nandi-welcome` 1.8.0)

Pedido: un lugar simple para la energía, la suspensión y la clave, porque pedir
la contraseña a cada rato molesta.

Está en el **Centro de control → Configuración básica**
(`nandi_ajustes.py`; también `nandi-welcome --centro --ajustes`).

| Opción | Ajuste de Plasma |
|---|---|
| Bloquear la pantalla si no la uso | `kscreenlockerrc` `[Daemon]` `Autolock`, `Timeout` |
| Pedir la contraseña al volver de la suspensión | `kscreenlockerrc` `[Daemon]` `LockOnResume` |
| Apagar la pantalla, suspender, botón, tapa | `powerdevilrc`, en los perfiles AC, Battery y LowBattery |
| Modo de energía | `powerprofilesctl` |
| Luz nocturna | `kwinrc` `[NightColor]` `Active` |

Cada control escribe solo cuando la persona lo cambia, sin contraseña de
administrador. «Al cerrar la tapa» aparece solo en notebooks. Lo elegido vale
igual enchufada o con batería.

**De fábrica** la pantalla se bloquea a los 15 minutos (antes 5, el valor de
Plasma); quien ya eligió otro tiempo lo conserva. Si se apaga el bloqueo,
*Seguridad de NandiOS* lo avisa (se puede omitir).
