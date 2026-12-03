#!/usr/bin/env python3
"""NandiOS: apply the app selection made in netinstall.

The installed system starts as a copy of the live one, which already has every
'por_defecto' app of the catalog. Netinstall only knows how to *add*
packages, so this job, which runs before the 'packages' module:

1. removes default apps the user unticked (pacman -Rns),
2. writes the ticked pacman apps for nandios-firstboot-packages.service,
   which installs on the first boot whatever 'packages' could not (no
   internet during the install),
3. takes Flatpak entries ('flatpak:<app-id>') out of the pacman operations;
   they are installed on the first boot with internet
   (nandios-firstboot-flatpaks.service), since the Chrome Flatpak cannot be
   installed from inside the installer's chroot.
"""
import os

import libcalamares
from libcalamares.utils import debug, target_env_call, warning

DEFAULTS = "/usr/share/nandios/installer/default-apps.txt"
SENTINEL = "nandios-release"   # hidden, always-selected netinstall group
FLATPAK = "flatpak:"


def pretty_name():
    return "Aplicando la selección de aplicaciones"


def _name(item):
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        return item.get("package")
    return None


def _selected(ops):
    names = set()
    for op in ops:
        for key in ("install", "try_install"):
            for item in op.get(key) or []:
                name = _name(item)
                if name:
                    names.add(name)
    return names


def _without_flatpaks(ops):
    clean = []
    for op in ops:
        op = dict(op)
        for key in ("install", "try_install"):
            if key in op:
                op[key] = [i for i in op[key] if not (_name(i) or "").startswith(FLATPAK)]
        clean.append(op)
    return clean


def _defaults():
    with open(DEFAULTS, encoding="utf-8") as fh:
        return [l.strip() for l in fh if l.strip() and not l.startswith("#")]


def _write_target(path, text, mode=0o644):
    root = libcalamares.globalstorage.value("rootMountPoint")
    full = os.path.join(root, path.lstrip("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.chmod(full, mode)


FIRSTBOOT_UNIT = """[Unit]
Description=NandiOS: install the Flatpak apps chosen in the installer
Wants=network-online.target
After=network-online.target
ConditionPathExists=/var/lib/nandios/firstboot-flatpaks

[Service]
Type=oneshot
ExecStart=/bin/sh -c 'flatpak install --system --noninteractive flathub $(cat /var/lib/nandios/firstboot-flatpaks) && rm -f /var/lib/nandios/firstboot-flatpaks'
Restart=on-failure
RestartSec=60

[Install]
WantedBy=multi-user.target
"""


def run():
    gs = libcalamares.globalstorage
    ops = gs.value("packageOperations") or []
    selected = _selected(ops)

    if SENTINEL not in selected:
        warning("netinstall selection not found; keeping the default apps")
        return None

    # 1. Default apps the user unticked.
    unticked = [p for p in _defaults() if not p.startswith(FLATPAK) and p not in selected]
    installed = [p for p in unticked if target_env_call(["pacman", "-Qq", p]) == 0]
    if installed:
        debug("removing unticked default apps: " + " ".join(installed))
        if target_env_call(["pacman", "-Rns", "--noconfirm"] + installed) != 0:
            warning("could not remove: " + " ".join(installed))

    # 2. Safety net for the pacman apps: 'packages' (next job) installs them
    #    now, but with no internet or a network that drops it skips them
    #    without a word (seen: "Modo juegos" ticked, not installed). The first
    #    boot installs whatever is still missing (nandios-defaults:
    #    nandios-firstboot-packages.service, retries until it works).
    wanted = sorted(n for n in selected if not n.startswith(FLATPAK) and n != SENTINEL)
    if wanted:
        _write_target("/var/lib/nandios/firstboot-packages", " ".join(wanted) + "\n")
        target_env_call(["systemctl", "enable", "nandios-firstboot-packages.service"])

    # 3. Flatpak apps.
    flatpaks =sorted(n[len(FLATPAK):] for n in selected if n.startswith(FLATPAK))
    gs.insert("packageOperations", _without_flatpaks(ops))
    if flatpaks:
        # Not installed from the installer: the Chrome Flatpak downloads Chrome
        # with an extra-data script that cannot run inside the chroot. A
        # service installs them on the first boot with internet (retrying).
        debug("flatpak apps for first boot: " + " ".join(flatpaks))
        _write_target("/var/lib/nandios/firstboot-flatpaks", " ".join(flatpaks) + "\n")
        _write_target("/etc/systemd/system/nandios-firstboot-flatpaks.service", FIRSTBOOT_UNIT)
        target_env_call(["systemctl", "enable", "nandios-firstboot-flatpaks.service"])
    return None
