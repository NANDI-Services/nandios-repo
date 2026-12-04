# Seguridad

NANDI es una empresa de ciberseguridad: los problemas de seguridad de NandiOS
son nuestra prioridad.

## Cómo reportar

**No abras un issue público.** Usá el reporte privado de GitHub:
[Report a vulnerability](https://github.com/NANDI-Services/nandios-repo/security/advisories/new).

Contanos qué encontraste, cómo reproducirlo y qué versión usás
(`/etc/os-release` y la fecha de la ISO). Te respondemos por ahí mismo,
coordinamos la solución y te damos el crédito si querés.

## Qué cubre

- Los paquetes propios de NandiOS (`packages/` en este repo) y la ISO
  ([nandios-iso](https://github.com/NANDI-Services/nandios-iso)).
- La firma del repositorio (`repo.rettercorp.com`, clave
  `B62712DF251946895F7A5617504E424481698866`) y el pipeline de publicación.

Los problemas de programas de terceros (Arch, KDE, Chrome, Flathub…)
reportalos a su proyecto. Si afectan especialmente a NandiOS, avisanos también.

## Versiones con soporte

NandiOS se actualiza de forma continua (*rolling*): solo la versión al día
recibe arreglos. NandiOS Update instala las correcciones solo.
