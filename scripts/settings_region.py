# Copyright (c) 2026 Arne Baeyens
# This work is licensed under the terms of the GNU GPL, version 2 or later.
# See the COPYING file in the top-level directory.
# SPDX-License-Identifier: GPL-2.0-or-later
"""The user settings in the parameter flash: the settings store's persistent image as a journal.

The persistent image is 0x5e records that tile one stretch of the settings store, listed by a
static record table (a pointer, a size and a flag each). Record 0 is a 0x180-byte header whose
word 0 is the total size and word 1 the format version.
The boot restore takes the newer of the region's two banks and copies the last occurrence of each
record out of it; one record missing, or a header that disagrees, and every persistent page goes
back to the firmware's defaults, which is what a zero-filled bank gives.

The bank is a journal: entries {u32 index, u32 length, data padded to 4} (the index must be below
0x5e and the length the record's size), each write session closed by {u32 "ENDM", u32 sequence},
erased flash (0xff) after the last session. So it carries no generic "ENDM" at the end of the
bank, which is why ParamFlash.put_bank keeps the terminator out of it.

The image comes from a dump of the settings store (Z 6II: 0x6c000 bytes from 0xc253d000; Z 7II:
0x84000 bytes from 0xb2551000) taken from an
emulated boot, with KEY=VALUE settings stored over it. A key is an InfoData key: a page in its
high byte, a cell of the page in its low byte; a cell wider than a word is given as
KEY=hex:BYTES, its raw bytes.
"""
import struct

from types import SimpleNamespace

from param_flash import ENDM, LOAD_BASE, detect_model

SETTINGS_REGION = 0x0F
PAGE_STRIDE, DESC_STRIDE = 0x1C, 0x10

# per body (param_flash.MODELS); the Z 7II values are in docs/z7ii_addresses.md
BODIES = {
    "z6ii": SimpleNamespace(
        records_va=0xC1873968, record_count=0x5E,
        image_va=0xC25614E4, image_size=0x18D94, image_version=0x14,
        store_va=0xC253D000, store_size=0x6C000,  # the settings store: where a dump starts, its length
        pages_va=0x11917284, page_count=0x52,  # InfoData's page table
        descs_va=0x1190B944,  # its cell descriptors
    ),
    "z7ii": SimpleNamespace(
        records_va=0xB1873A58, record_count=0x5E,
        image_va=0xB25753E4, image_size=0x18D80, image_version=0x14,
        store_va=0xB2551000, store_size=0x84000,  # a window around all of InfoData's DRAM
        pages_va=0x11906924, page_count=0x52,
        descs_va=0x118FB024,
    ),
}

# the Z 6II values, under their old names
_Z6 = BODIES["z6ii"]
RECORDS_VA, RECORD_COUNT = _Z6.records_va, _Z6.record_count
IMAGE_VA, IMAGE_SIZE, IMAGE_VERSION = _Z6.image_va, _Z6.image_size, _Z6.image_version
STORE_VA, STORE_SIZE = _Z6.store_va, _Z6.store_size
PAGES_VA, PAGE_COUNT, DESCS_VA = _Z6.pages_va, _Z6.page_count, _Z6.descs_va


def body(image):
    """The master image's body: (param_flash.Model, its settings constants)."""
    m = detect_model(image)
    return m, BODIES[m.name]


def records(image):
    """The persistent image's [(address, size)] from the static record table, checked to tile it."""
    m, b = body(image)
    off = m.va_to_file(b.records_va)
    recs = [struct.unpack_from("<II", image, off + 12 * i) for i in range(b.record_count)]
    addr = b.image_va
    for i, (ptr, size) in enumerate(recs):
        if ptr != addr:
            raise ValueError(f"settings record {i:#x} at {ptr:#x}, expected {addr:#x}")
        addr += size
    if addr - b.image_va != b.image_size:
        raise ValueError(f"settings records cover {addr - b.image_va:#x} bytes, not the image's")
    return recs


def cell(image, key):
    """InfoData key -> (value address, size), refusing a key past its page's count. The page table
    does not bound the index, so an out-of-range key silently names another page's cell.
    """
    _, b = body(image)
    page, sub = key >> 8, key & 0xFF
    if page >= b.page_count:
        raise ValueError(f"InfoData key {key:#06x}: no page {page:#x}")
    entry = b.pages_va - LOAD_BASE + page * PAGE_STRIDE
    base, count = struct.unpack_from("<HH", image, entry + 0xC)
    if sub >= count:
        raise ValueError(f"InfoData key {key:#06x}: page {page:#x} has only {count:#x} keys")
    size, ptr = struct.unpack_from(
        "<II", image, b.descs_va - LOAD_BASE + (base + sub) * DESC_STRIDE + 4
    )
    return ptr, size


def parse_setting(text):
    """KEY=VALUE, both in any base int() accepts, or KEY=hex:BYTES for the cell's raw bytes."""
    key, _, value = text.partition("=")
    if not value:
        raise ValueError(f"setting {text!r}: want KEY=VALUE")
    if value.startswith("hex:"):
        return int(key, 0), bytes.fromhex(value[4:])
    return int(key, 0), int(value, 0)


def journal(layout, image, store, settings=()):
    """{bank: content} for the settings region: bank A one write session holding every record of
    the persistent image (from the store dump `store`, with `settings` [(key, value)] stored over
    it, little-endian in the key's size), sequence 0, then erased flash; bank B erased."""
    _, b = body(image)
    IMAGE_VA, IMAGE_SIZE = b.image_va, b.image_size  # noqa: N806
    lo = IMAGE_VA - b.store_va
    if len(store) < lo + IMAGE_SIZE:
        raise ValueError(f"the dump's {len(store):#x} bytes do not reach the settings image")
    persistent = bytearray(store[lo : lo + IMAGE_SIZE])
    if struct.unpack_from("<II", persistent, 0) != (IMAGE_SIZE, b.image_version):
        raise ValueError("the dump's settings header is not a restored image's")
    for key, value in settings:
        ptr, size = cell(image, key)
        if not IMAGE_VA <= ptr <= ptr + size <= IMAGE_VA + IMAGE_SIZE:
            raise ValueError(f"InfoData key {key:#06x} ({ptr:#x}) is not in the persistent image")
        if isinstance(value, bytes):  # a cell wider than a word, such as the clock's
            if len(value) > size:
                raise ValueError(f"InfoData key {key:#06x}: {len(value)} bytes for {size}")
            data = value
        else:
            data = value.to_bytes(4, "little")[: min(size, 4)]
        persistent[ptr - IMAGE_VA : ptr - IMAGE_VA + len(data)] = data
    session = bytearray()
    for i, (ptr, size) in enumerate(records(image)):
        session += struct.pack("<II", i, size) + persistent[ptr - IMAGE_VA : ptr - IMAGE_VA + size]
        session += bytes(-size % 4)
    session += struct.pack("<II", ENDM, 0)
    holder = layout.holders[layout.regions[SETTINGS_REGION].holder]
    (bank_a, bank_b), size = holder.banks, holder.size
    if len(session) > size:
        raise ValueError(f"settings journal {len(session):#x} bytes overflows its {size:#x} bank")
    return {bank_a: bytes(session) + b"\xff" * (size - len(session)), bank_b: b"\xff" * size}
