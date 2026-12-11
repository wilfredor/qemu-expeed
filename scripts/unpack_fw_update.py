#!/usr/bin/env python3
# Copyright (c) 2026 Arne Baeyens
# This work is licensed under the terms of the GNU GPL, version 2 or later.
# See the COPYING file in the top-level directory.
# SPDX-License-Identifier: GPL-2.0-or-later
"""Unpack the firmware update file:
write the two components the emulator boots, the master and slave images.
Based on Simeon Pilgrim's Firmware.cs (https://github.com/simeonpilgrim/nikon-firmware-tools).
"""
import argparse
import hashlib
import os
import re
import struct

import numpy as np

FIRMWARE_CS_PATH = "/opt/nikon-firmware-tools/Firmware.cs"  # fetched by the Dockerfile
DECODE_OFFSET = 0x20
# Per camera: the update file, its sha256, and the master and slave Expeed images.
# Both bodies use the same container and the same XOR tables.
MODELS = {
    "z6ii": dict(
        camera="Z6II",
        file="Z6_2_0170.bin",
        sha256="5a9640b4c07abe1ecbf5a52655cbec6b893bba045bb2a1a1d21055b9f8f9d06d",
        components=("eg1850_mas_01700", "eg1850_sla_01700"),
    ),
    "z7ii": dict(
        camera="Z7II",
        file="Z7_2_0170.bin",
        sha256="fc0e94f57500a1f0e287c6b9a036c81a5ffceccb8432a377d645b3fa35a19b6a",
        components=("eg1840_mas_01700", "eg1840_sla_01700"),
    ),
}
# The Z6II values, kept under their old names
FIRMWARE_SHA256 = MODELS["z6ii"]["sha256"]
COMPONENTS = MODELS["z6ii"]["components"]


def load_tables(path=FIRMWARE_CS_PATH):
    """Firmware.cs's three 256-entry XOR tables, as uint8 arrays."""
    if not os.path.exists(path):
        raise SystemExit(f"{path} not found: it is fetched when the Docker image is built")
    src = open(path, encoding="utf-8", errors="replace").read()

    def table(name):
        m = re.search(name + r"\s*=\s*\{(.*?)\};", src, re.S)
        if not m:
            raise SystemExit(f"table {name} not found in {path}")
        # & 0xFF: Ord3 holds a 0x100, which the decode truncates
        t = [int(x, 16) & 0xFF for x in re.findall(r"0x[0-9A-Fa-f]+", m.group(1))]
        if len(t) != 256:
            raise SystemExit(f"table {name} in {path} has {len(t)} entries, not 256")
        return np.array(t, np.uint8)

    return table("Xor_Ord1"), table("Xor_Ord2"), table("Xor_Ord3")


def decode(data, o1, o2, o3):
    i = np.arange(len(data) - DECODE_OFFSET, dtype=np.uint32)
    enc = np.frombuffer(data, np.uint8, offset=DECODE_OFFSET)
    return (enc ^ o1[i & 0xFF] ^ o2[(i >> 8) & 0xFF] ^ o3[(i >> 16) & 0xFF]).tobytes()


def write_components(pkg, dst, components=COMPONENTS):
    """Write the components out of the decoded package's table into dst."""
    count = struct.unpack_from(">I", pkg, 0x20)[0]
    if not 0 < count < 64:
        raise SystemExit(f"implausible component count {count}: the decode failed")
    found = {}
    for k in range(count):
        p = 0x30 + 32 * k
        name = pkg[p : p + 16].split(b"\x00")[0].decode("ascii", "replace")
        start, length = struct.unpack_from(">II", pkg, p + 16)
        found[name] = pkg[start : start + length]
    os.makedirs(dst, exist_ok=True)
    for name in components:
        if name not in found:
            raise SystemExit(f"no component {name} in the update")
        path = os.path.join(dst, name)
        with open(path, "wb") as f:
            f.write(found[name])
        print(f"  {name}  {len(found[name]):#x} bytes -> {path}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("firmware", help="the firmware update file, Z6_2_0170.bin or Z7_2_0170.bin")
    ap.add_argument("-o", "--out", default="out", help="output directory")
    ap.add_argument("--model", choices=sorted(MODELS), default="z6ii", help="camera (default z6ii)")
    ap.add_argument("--firmware-cs", default=FIRMWARE_CS_PATH, help=argparse.SUPPRESS)
    # Only for tests with synthetic packages: real updates must match the sha256.
    ap.add_argument("--test-skip-sha256", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()
    model = MODELS[args.model]

    data = open(args.firmware, "rb").read()
    if hashlib.sha256(data).hexdigest() != model["sha256"]:
        if not args.test_skip_sha256:
            raise SystemExit(
                f"{args.firmware} is not the {model['camera']} firmware update 1.70 "
                f"({model['file']}): its sha256 differs"
            )
        print("  test mode: sha256 check skipped")
    write_components(decode(data, *load_tables(args.firmware_cs)), args.out, model["components"])


if __name__ == "__main__":
    main()
