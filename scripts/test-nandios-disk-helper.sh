#!/usr/bin/env bash
# Pruebas de nandios-disk-helper SIN root, con imágenes de disco. Uso: scripts/test-nandios-disk-helper.sh
cd "$(dirname "$0")/../packages/nandios-tools" || exit 1
H="bash $PWD/nandios-disk-helper"; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
fail=0
expect() { # descripción, estado esperado, salida
  if grep -q "^STATUS=$2$" <<<"$3"; then echo "ok   $1"; else echo "FALLA $1 (esperaba $2)"; echo "$3" | sed 's/^/     /'; fail=1; fi
}
export NANDIOS_ALLOW_FILES=1
truncate -s 64M "$T/ext.img";  mkfs.ext4 -q -F "$T/ext.img"
truncate -s 64M "$T/ntfs.img"; mkfs.ntfs -F -Q -q "$T/ntfs.img" >/dev/null 2>&1
truncate -s 64M "$T/fat.img";  mkfs.vfat -F 32 "$T/fat.img" >/dev/null
truncate -s 64M "$T/vacio.img"
expect "ext4 limpio"        ok          "$($H check "$T/ext.img")"
expect "ntfs limpio"        ok          "$($H check "$T/ntfs.img")"
expect "fat32 limpio"       ok          "$($H check "$T/fat.img")"
expect "sin formato"        unsupported "$($H check "$T/vacio.img")"
# NTFS con $MFTMirr distinto de $MFT (lo que dejó el corte de luz real): desfase benigno en el espejo.
python3 - "$T/ntfs.img" <<'PY'
import struct, sys
f = open(sys.argv[1], "r+b"); b = f.read(512)
spc = b[13]; mft = struct.unpack_from("<q", b, 0x30)[0]; mir = struct.unpack_from("<q", b, 0x38)[0]
f.seek(mir * spc * 512 + 3 * 1024); rec = bytearray(f.read(1024))  # registro 3 ($Volume) del espejo
rec[0x10] ^= 1  # número de secuencia: difiere de $MFT pero no rompe nada
f.seek(mir * spc * 512 + 3 * 1024); f.write(rec)
PY
expect "ntfs con espejo MFT distinto" dirty "$($H check "$T/ntfs.img")"
expect "reparar ntfs"       ok          "$($H repair "$T/ntfs.img")"
expect "ntfs tras reparar"  ok          "$($H check "$T/ntfs.img")"
# NTFS con la marca de sucio y nada más roto (ntfsfix sin -d la pone).
ntfsfix "$T/ntfs.img" >/dev/null 2>&1
expect "ntfs marcado sucio"   dirty       "$($H check "$T/ntfs.img")"
expect "reparar ntfs sucio"   ok          "$($H repair "$T/ntfs.img")"
expect "ntfs sucio reparado"  ok          "$($H check "$T/ntfs.img")"
unset NANDIOS_ALLOW_FILES
for d in /etc/passwd ../x /dev/null; do expect "rechaza $d" error "$($H check $d)"; done
for d in $(lsblk -nrpo NAME,MOUNTPOINTS | awk '$2 ~ /^\/(boot|home|usr|var)?(\/|$)/ {print $1}' | head -3); do
  [ "$(lsblk -dno TYPE $d)" = part ] && expect "rechaza partición del sistema $d" error "$($H check $d)"; done
for d in $(lsblk -dnpo NAME,TYPE | awk '$2=="disk"{print $1}'); do
  lsblk -nrpo NAME "$d" | grep -qv "^$d$" && expect "rechaza disco entero $d" error "$($H check $d)"; done
exit $fail
