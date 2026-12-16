#!/bin/sh
# NandiOS launcher for UniGetUI.
# UniGetUI is a pacman package from [nandios] and is updated by pacman (from
# UniGetUI itself, Discover or pacman -Syu). Its built-in self-updater cannot
# replace a root-owned /opt/unigetui and would only show a "cannot update
# itself" banner, so it is switched off. UniGetUI stores boolean settings as
# flag files in the user's configuration directory.
cfg="${XDG_DATA_HOME:-$HOME/.local/share}/UniGetUI/Configuration"
if [ ! -e "$cfg/DisableAutoUpdateWingetUI" ]; then
  mkdir -p "$cfg" 2>/dev/null && : > "$cfg/DisableAutoUpdateWingetUI" 2>/dev/null
fi
# No usage statistics to the maker unless the person turns them on: set once,
# so whoever enables them again in UniGetUI keeps them.
if [ ! -e "$cfg/.nandios-telemetry-set" ]; then
  mkdir -p "$cfg" 2>/dev/null && : > "$cfg/DisableTelemetry" 2>/dev/null && : > "$cfg/.nandios-telemetry-set" 2>/dev/null
fi
exec /opt/unigetui/UniGetUI "$@"
