#!/usr/bin/env python3
"""Offline builder for LX04 boot_b Magisk + authenticated USB ADB image (V6 pattern)."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess

from dissect.extfs import ExtFS

ROOT = Path(__file__).resolve().parents[1]
BACKUPS = ROOT / "backups/lx04_stock_2.42.118/partitions"
MAGISK = ROOT / "tools/magisk/host"
WORK = ROOT / "work"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cpio_entries(data: bytes) -> dict[str, bytes]:
    entries = {}
    position = 0
    while position + 110 <= len(data):
        header = data[position : position + 110]
        if header[:6] not in (b"070701", b"070702"):
            raise ValueError("Unexpected CPIO header")
        fields = [int(header[6 + i * 8 : 14 + i * 8], 16) for i in range(13)]
        size, name_size = fields[6], fields[11]
        name = data[position + 110 : position + 110 + name_size - 1].decode()
        start = (position + 110 + name_size + 3) & ~3
        end = start + size
        if end > len(data):
            raise ValueError("Truncated CPIO entry")
        if name == "TRAILER!!!":
            return entries
        entries[name] = data[start:end]
        position = (end + 3) & ~3
    raise ValueError("CPIO trailer missing")


def run(args: list[str], cwd: Path, log) -> None:
    subprocess.run(args, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, check=True)


def main() -> None:
    stock_boot = BACKUPS / "boot_b.bin"
    stock_system = BACKUPS / "system_b.bin"
    pub_path = WORK / "adbkey.pub"

    assert stock_boot.stat().st_size == 0x1000000
    host_key = pub_path.read_bytes().strip()
    assert len(host_key.split()[0]) > 500 and b"PRIVATE KEY" not in host_key

    with stock_system.open("rb") as f:
        fs = ExtFS(f)
        stock_keys = fs.get("/adb_keys").open().read().rstrip(b"\n")
    keys = stock_keys + b"\n"
    if host_key.split()[0] not in stock_keys:
        keys += host_key + b"\n"
    print(f"Loaded stock /adb_keys ({len(stock_keys)} bytes) + host pubkey ({len(host_key)} bytes)")

    rc = b"""on post-fs-data
    start lx04-adb-authorize
    restorecon /adb_keys
    setprop service.adb.tcp.port -1
    setprop persist.sys.usb.config accessory,adb

on property:sys.boot_completed=1
    exec_background u:r:magisk:s0 root root -- /system/bin/settings put global adb_enabled 1

service lx04-adb-authorize /system/bin/sh ${MAGISKTMP}/lx04-adb-auth.sh ${MAGISKTMP}/lx04-adb-keys
    user root
    group root shell
    seclabel u:r:magisk:s0
    disabled
    oneshot

on property:sys.usb.config=adb && property:sys.usb.configfs=1
    write /config/usb_gadget/g1/bcdDevice 0x0600
"""

    auth_sh = (
        b"""#!/system/bin/sh
status=0x0601
src=$1
if [ ! -r "$src" ]; then
    status=0x06e1
elif ! /system/bin/mount -o bind "$src" /adb_keys; then
    status=0x06e2
else
    /system/bin/restorecon /adb_keys
    if ! /system/bin/grep -qF \""""
        + host_key.split()[0]
        + b"""\" /adb_keys; then
        status=0x06e3
    fi
fi
i=0
while [ "$i" -lt 90 ]; do
    [ "$(/system/bin/getprop sys.boot_completed)" = 1 ] && break
    /system/bin/sleep 1
    i=$((i+1))
done
/system/bin/sleep 3
g=/config/usb_gadget/g1
if [ -e "$g/bcdDevice" ]; then
    printf '%s' "$status" > "$g/bcdDevice"
    printf 'none' > "$g/UDC"
    /system/bin/sleep 1
    /system/bin/getprop sys.usb.controller > "$g/UDC"
fi
"""
    )

    patch_dir = WORK / "boot_patch_b"
    if patch_dir.exists():
        shutil.rmtree(patch_dir)
    patch_dir.mkdir(parents=True, mode=0o700)

    for name in ("magiskboot", "magiskinit", "magisk", "init-ld", "stub.apk", "boot_patch.sh"):
        shutil.copy2(MAGISK / name, patch_dir / name)
    (patch_dir / "magiskboot").chmod(0o755)

    out_img = WORK / "boot_b-magisk-adb.img"
    log_path = WORK / "boot_patch_b.log"

    with log_path.open("wb") as log:
        run(["./magiskboot", "unpack", str(stock_boot)], patch_dir, log)
        original_kernel = (patch_dir / "kernel").read_bytes()
        needle = b"skip_initramfs\0"
        replacement = b"want_initramfs\0"
        if original_kernel.count(needle) != 1:
            raise ValueError(f"Expected 1 skip_initramfs marker, found {original_kernel.count(needle)}")
        original_cpio = cpio_entries((patch_dir / "ramdisk.cpio").read_bytes())

        env = os.environ.copy()
        env.update(
            SOURCEDMODE="true",
            BOOTMODE="false",
            KEEPVERITY="true",
            KEEPFORCEENCRYPT="true",
            PATCHVBMETAFLAG="false",
            RECOVERYMODE="false",
            LEGACYSAR="true",
        )
        wrapper = (
            'ui_print() { printf "%s\\n" "$*"; }; '
            'abort() { printf "%s\\n" "$*" >&2; exit 1; }; '
            '. ./boot_patch.sh "$1"'
        )
        subprocess.run(
            ["/bin/bash", "-c", wrapper, "patch", str(stock_boot)],
            cwd=patch_dir,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )

        (patch_dir / "lx04-adb.rc").write_bytes(rc)
        (patch_dir / "lx04-adb-keys").write_bytes(keys)
        (patch_dir / "lx04-adb-auth.sh").write_bytes(auth_sh)

        run(
            [
                "./magiskboot",
                "cpio",
                "ramdisk.cpio",
                "add 0644 overlay.d/lx04-adb.rc lx04-adb.rc",
                "add 0644 overlay.d/sbin/lx04-adb-keys lx04-adb-keys",
                "add 0755 overlay.d/sbin/lx04-adb-auth.sh lx04-adb-auth.sh",
            ],
            patch_dir,
            log,
        )

        run(["./magiskboot", "repack", str(stock_boot), str(out_img)], patch_dir, log)
        assert out_img.stat().st_size == stock_boot.stat().st_size == 0x1000000

        verify_dir = patch_dir / "verify"
        verify_dir.mkdir()
        run([str(patch_dir / "magiskboot"), "unpack", str(out_img)], verify_dir, log)
        assert (verify_dir / "kernel").read_bytes() == original_kernel.replace(needle, replacement)
        entries = cpio_entries((verify_dir / "ramdisk.cpio").read_bytes())
        assert entries["overlay.d/lx04-adb.rc"] == rc
        assert entries["overlay.d/sbin/lx04-adb-keys"] == keys
        assert entries["overlay.d/sbin/lx04-adb-auth.sh"] == auth_sh
        assert entries["init"] == (MAGISK / "magiskinit").read_bytes()
        assert entries["prop.default"] == original_cpio["prop.default"]
        assert b"ro.adb.secure=1\n" in entries["prop.default"]
        assert b"KEEPFORCEENCRYPT=true\n" in entries[".backup/.magisk"]
        assert b"KEEPVERITY=true\n" in entries[".backup/.magisk"]

        old, new = stock_boot.read_bytes(), out_img.read_bytes()
        assert old[:8] == new[:8] == b"ANDROID!"
        for offset in (12, 20, 24, 28, 32, 36, 40, 44):
            assert struct.unpack_from("<I", old, offset) == struct.unpack_from("<I", new, offset)
        assert old[48:576] == new[48:576]

    out_img.chmod(0o600)
    meta = {
        "stock_boot_b_sha256": sha256(stock_boot),
        "patched_boot_b_sha256": sha256(out_img),
        "size": out_img.stat().st_size,
        "checks_passed": True,
    }
    (WORK / "boot_b-magisk-adb.json").write_text(json.dumps(meta, indent=2) + "\n")
    print("SUCCESS:", json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
