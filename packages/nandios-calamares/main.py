#!/usr/bin/env python3
"""NandiOS: apply the apps chosen in the installer's step-by-step pages.

The installed system starts as a copy of the live one (only the NandiOS base:
since 2026-12-03 every app is chosen in the installer's step-by-step pages,
Calamares packagechooser, and downloaded). This job:

1. writes the chosen pacman apps for nandios-firstboot-packages.service,
   which installs on the first boot whatever could not be installed now,
2. tries to install them now, without ever failing the install: Calamares'
   own 'packages' module aborts the whole install when 'pacman -Sy' fails
   (seen 2026-12-03 on a real PC: "pacman -Sy devolvió el código de error
   1"), so it is no longer in the sequence; a network problem only means the
   apps arrive on the first boot,
3. takes Flatpak entries ('flatpak:<app-id>') out of the pacman operations;
   they are installed on the first boot with internet, since the Chrome
   Flatpak cannot be installed from inside the installer's chroot,
4. leaves the chosen apps' plain names for the Bienvenida, which shows each
   pending app's progress on the first boot (nandios-firstboot-apps).
"""
import json
import os

import libcalamares
from libcalamares.utils import debug, target_env_call, warning

SENTINEL = "nandios-release"   # old netinstall marker: never a "chosen app"
FLATPAK = "flatpak:"


def pretty_name():
    return "Descargando las apps que elegiste"


def _pacman(args):
    return target_env_call(["pacman", "--noconfirm", "--needed"] + args)


def _install_now(wanted):
    """Best effort: everything at once, else one by one. Never raises.

    Always on an up-to-date system: installing from a fresh database on top of
    the ISO's older packages is a partial upgrade, which breaks apps and leaves
    NVIDIA with a module for another kernel.
    """
    for attempt in range(3):
        if target_env_call(["pacman", "-Sy", "--noconfirm"]) == 0:
            break
        warning("pacman -Sy failed (attempt %d)" % (attempt + 1))
    else:
        warning("no package database: the chosen apps install on the first boot")
        return
    keyrings = ["-S", "archlinux-keyring", "nandios-keyring"]
    if _pacman(keyrings) != 0 or _pacman(["-Su"]) != 0:
        warning("system upgrade failed: the chosen apps install on the first boot")
        return
    if _pacman(["-S"] + wanted) == 0:
        return
    missing = []
    for i, pkg in enumerate(wanted):
        libcalamares.job.setprogress(i / max(len(wanted), 1))
        if _pacman(["-S", pkg]) != 0:
            missing.append(pkg)
    if missing:
        warning("left for the first boot: " + " ".join(missing))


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






def _write_target(path, text, mode=0o644):
    root = libcalamares.globalstorage.value("rootMountPoint")
    full = os.path.join(root, path.lstrip("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.chmod(full, mode)


# The installer's apps with their plain names (scripts/catalog-installer.py),
# so the first-boot window says "LibreOffice", not libreoffice-fresh-es.
APP_NAMES = "/usr/share/nandios/installer-apps.json"


def _write_names(selected):
    """The chosen apps, in the installer's order, with their plain names."""
    try:
        with open(APP_NAMES, encoding="utf-8") as fh:
            apps = json.load(fh)
    except (OSError, ValueError) as e:
        warning("no app names: %s" % e)
        return
    chosen = [a for a in apps if any(p in selected for p in a.get("packages", []))]
    _write_target("/var/lib/nandios/firstboot-apps.json",
                  json.dumps(chosen, ensure_ascii=False) + "\n")


def _working_dns():
    """Give the target a resolv.conf that works inside the installer.

    networkcfg copies the live system's /etc/resolv.conf *symlink*
    (systemd-resolved's stub, ../run/systemd/resolve/stub-resolv.conf), but
    the target's /run is an empty tmpfs: nothing resolved, every download
    failed ("Could not resolve host", 2026-12-03). A plain copy of the live
    file (nameserver 127.0.0.53: the live resolved, same network) works; the
    last finalize command puts the symlink back.
    """
    root = libcalamares.globalstorage.value("rootMountPoint")
    target = os.path.join(root, "etc/resolv.conf")
    try:
        with open("/etc/resolv.conf", encoding="utf-8") as fh:
            text = fh.read()
        if os.path.islink(target) or os.path.exists(target):
            os.remove(target)
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(text)
    except OSError as e:
        warning("could not prepare resolv.conf: %s" % e)


def run():
    _working_dns()
    gs = libcalamares.globalstorage
    ops = gs.value("packageOperations") or []
    selected = _selected(ops)
    debug("choices from the installer pages: " + " ".join(sorted(selected)))

    # 1. The pacman apps: listed first for the first boot (nandios-defaults:
    #    nandios-firstboot-packages.service installs whatever is still
    #    missing, retrying until it works), then installed now if the network
    #    allows. A failure here never stops the install.
    wanted = sorted(n for n in selected if not n.startswith(FLATPAK) and n != SENTINEL)
    if wanted:
        _write_target("/var/lib/nandios/firstboot-packages", " ".join(wanted) + "\n")
        _install_now(wanted)
        # pacman's gpg-agent would keep running inside the target (disk busy)
        target_env_call(["gpgconf", "--homedir", "/etc/pacman.d/gnupg", "--kill", "all"])

    # 2. Flatpak apps (Chrome, Brave, Zoom...): out of the pacman operations,
    #    installed on the first boot with internet.
    flatpaks = sorted(n[len(FLATPAK):] for n in selected if n.startswith(FLATPAK))
    gs.insert("packageOperations", [])   # nothing left for any 'packages' job
    if flatpaks:
        # Not installed from the installer: the Chrome Flatpak downloads Chrome
        # with an extra-data script that cannot run inside the chroot.
        debug("flatpak apps for first boot: " + " ".join(flatpaks))
        _write_target("/var/lib/nandios/firstboot-flatpaks", " ".join(flatpaks) + "\n")

    # 3. One service (nandios-defaults: nandios-firstboot-apps) installs on the
    #    first boots with internet whatever is still missing, retrying, and
    #    reports each app's progress to the Bienvenida. Lists it has nothing
    #    to do for are just removed by it.
    if wanted or flatpaks:
        _write_names(selected)
        target_env_call(["systemctl", "enable", "nandios-firstboot-packages.service"])
    return None
