#!/usr/bin/env python3
"""Unlock seccfg (1->3) and flash patched boot_b in one BROM/DA session, with readback & auto-rollback."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
BACKUPS = ROOT / "backups/lx04_stock_2.42.118/partitions"
WORK = ROOT / "work"
sys.path.insert(0, str(ROOT / "tools/mtkclient"))

from mtkclient.config.mtk_config import MtkConfig
from mtkclient.Library.DA.mtk_da_handler import DaHandler
from mtkclient.Library.Hardware.seccfg import SecCfgV4
from mtkclient.Library.mtk_class import Mtk

BOOT_A = 0x4DC0000
BOOT_B = 0x5DC0000
SECCFG = 0x4C80000
PARA = 0x6DC0000


def require(cond: bool, msg: str) -> None:
    if not cond:
        raise RuntimeError(msg)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_flash(mtk, addr: int, size: int) -> bytes:
    data = mtk.daloader.readflash(addr, size, "", "user", display=False)
    require(isinstance(data, (bytes, bytearray)) and len(data) == size, f"Incomplete read at {addr:#x}")
    return bytes(data)


def write_and_verify(mtk, addr: int, data: bytes) -> None:
    require(
        (addr == BOOT_B and len(data) == 0x1000000)
        or (addr == SECCFG and len(data) == 0x200),
        f"Write outside allowed region: {addr:#x} len={len(data):#x}",
    )
    ok = mtk.daloader.writeflash(addr, len(data), "", parttype="user", wdata=data, display=True)
    require(ok, f"Write failed at {addr:#x}")
    rb = read_flash(mtk, addr, len(data))
    require(rb == data, f"Readback mismatch at {addr:#x}")


def connect_brom():
    config = MtkConfig()
    config.reconnect = False
    mtk = Mtk(config=config)
    da = DaHandler(mtk, loglevel=20)
    mtk = da.connect(mtk, str(WORK))
    require(mtk is not None, "Failed to connect to BROM")
    mtk = da.configure_da(mtk)
    require(mtk is not None, "Failed to enter DA mode")
    require(mtk.config.hwcode == 0x8167, f"Unexpected hwcode: {mtk.config.hwcode:#x}")
    return mtk


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restore", action="store_true", help="Restore stock boot_b and seccfg")
    args = parser.parse_args()

    stock_a = (BACKUPS / "boot_a.bin").read_bytes()
    stock_b = (BACKUPS / "boot_b.bin").read_bytes()
    stock_cfg = (BACKUPS / "seccfg.bin").read_bytes()
    patched_b = (WORK / "boot_b-magisk-adb.img").read_bytes()
    meta = json.loads((WORK / "boot_b-magisk-adb.json").read_text())

    require(len(stock_b) == len(patched_b) == 0x1000000, "Unexpected boot_b size")
    require(sha256_bytes(patched_b) == meta["patched_boot_b_sha256"], "Patched boot_b hash mismatch")
    require(len(stock_cfg) == 0x40000, "Unexpected seccfg size")

    print("Local files validated. Waiting for LX04 in BROM mode (hold Volume+ and plug USB)...", flush=True)
    mtk = connect_brom()
    try:
        live_a = read_flash(mtk, BOOT_A, 0x1000000)
        live_b = read_flash(mtk, BOOT_B, 0x1000000)
        live_cfg = read_flash(mtk, SECCFG, 0x40000)
        require(live_a == stock_a, "Fallback boot_a does not match backup; aborting")

        if args.restore:
            print("Restoring stock boot_b and seccfg...", flush=True)
            write_and_verify(mtk, BOOT_B, stock_b)
            write_and_verify(mtk, SECCFG, stock_cfg[:512])
            require(read_flash(mtk, SECCFG, 0x40000) == stock_cfg, "Full seccfg restore verification failed")
            print("Stock boot_b and seccfg restored & verified!", flush=True)
            mtk.daloader.shutdown(bootmode=1)
            return

        require(live_b == stock_b, "Live boot_b differs from stock backup; aborting")
        require(live_cfg == stock_cfg, "Live seccfg differs from stock backup; aborting")

        para = read_flash(mtk, PARA, 0x1000)
        require(struct.unpack_from("<I", para, 0x800)[0] == 0x19191100, "Unexpected para slot magic")
        require((para[0x806] & 7) > (para[0x805] & 7), "Slot B is not preferred")

        extension = mtk.daloader.xft or mtk.daloader.lft
        require(extension is not None, "DA crypto extension unavailable")
        hwc = extension.cryptosetup()
        original = SecCfgV4(hwc, mtk)
        require(original.parse(live_cfg), "Original seccfg crypto validation failed")
        require(original.lock_state == 1 and original.seccfg_size == 60, f"Unexpected lock_state={original.lock_state}")

        ok, block = original.create(lockflag="unlock", critical=False)
        require(ok and len(block) == 512, "Failed to build unlocked seccfg")
        unlocked_cfg = bytes(block[:60]) + live_cfg[60:]
        require(struct.unpack_from("<I", unlocked_cfg, 12)[0] == 3, "Expected lock_state 3")
        require(unlocked_cfg[:12] == live_cfg[:12] and unlocked_cfg[16:28] == live_cfg[16:28], "Header mismatch")

        check = SecCfgV4(hwc, mtk)
        require(check.parse(unlocked_cfg) and check.lock_state == 3, "Unlocked seccfg failed parse check")
        ok_rt, restored = check.create(lockflag="lock", critical=False)
        require(ok_rt and bytes(restored[:60]) == live_cfg[:60], "seccfg round-trip mismatch")

        (WORK / "seccfg-unlocked.bin").write_bytes(unlocked_cfg)
        print("seccfg unlock candidate verified (round-trip OK). Writing seccfg and boot_b...", flush=True)

        try:
            write_and_verify(mtk, SECCFG, unlocked_cfg[:512])
            write_and_verify(mtk, BOOT_B, patched_b)
        except Exception:
            print("Write/verify error! Rolling back to stock boot_b and seccfg...", flush=True)
            write_and_verify(mtk, BOOT_B, stock_b)
            write_and_verify(mtk, SECCFG, stock_cfg[:512])
            raise

        print("SUCCESS: seccfg unlocked & patched boot_b written and readback-verified! Booting device...", flush=True)
        mtk.daloader.shutdown(bootmode=1)
    finally:
        mtk.port.close(reset=False)


if __name__ == "__main__":
    main()
