# The Z 7II machine (`-M z7ii`)

The Nikon Z 7II is built like the Z 6II: two Expeed 6 SoCs, the same peripherals, a 45.7 MP
sensor in place of the 24.5 MP one. The `z7ii` machine is the `z6ii` machine with the master's
memory map and the few firmware addresses the models read taken from the Z 7II's firmware
C 1.70 (`Z7_2_0170.bin`, master `eg1840_mas_01700`, slave `eg1840_sla_01700`).
Where each address comes from is in [Z 7II addresses](z7ii_addresses.md).

Status: the firmware boots from reset, starts the RTOS and its tasks, takes the power-on
event and shows live view of the scene with the shooting screen over it. Auto exposure and
the shot counter are not right yet, and a shutter press does not write a file: the release
is refused because the second card slot never reports ready, so the remaining-shot count
stays 0 (see [Open differences](#open-differences)).

## What differs from `z6ii`

The two machines share every source file; `qemu/z6ii.c` holds a table of the bodies
(`ExpeedModel`, declared in `qemu/expeed6.h`) and registers one machine type per entry.

| | `z6ii` | `z7ii` |
|---|---|---|
| machine description | Nikon Z 6II: Expeed master (eg1850_mas) | Nikon Z 7II: Expeed master (eg1840_mas) |
| master DRAM | 0x80100000..0xffffffff | 0x50000000..0xffffffff, and 64 KiB at 0x40000000 |
| DualEngine ring without a slave | RAM at 0xc7ef0000 | RAM at 0xb7cf0000 |
| RTOS memory the DMA models keep out of | 0xc1800000..0xc6100000 | 0xb1800000..0xb5f00000 |
| sensor parameter block the sensor model peeks at | 0xc18a7694 | 0xb18a769c (the driver does not fill the fields the model reads: exposure factor 1, no digital gain) |
| MIPU stream page (device memory, not DRAM) | 0x80000000..0x800fffff | 0x40000000..0x400fffff |
| DRAM floor the image models check buffers against | 0x80000000 | 0x50000000 |
| XQD serial | Z6II-XQD | Z7II-XQD |
| slave DRAM, LLI window, SoC peripherals | | same |

The scripts take the body from the image or from `MODEL`/`EXPEED_MACHINE`:

- `scripts/param_flash.py` recognises the master image by its holder table
  (`param_flash.MODELS`), so `make_flash_image.py` builds Z 7II flash images with no option;
- `scripts/settings_region.py` has the Z 7II settings store (`BODIES["z7ii"]`);
- `scripts/emu/drive_poweron.py` runs `-M $EXPEED_MACHINE` (default `z6ii`) with that body's
  device-state object and payload address;
- `scripts/emu/run_emulator.sh` and `scripts/emu/default_settings.sh` take `MODEL=z7ii`.

The synthetic parameter banks (`synth_param_banks.py`) are written at the Z 7II's region
places. Their contents are the Z 6II's, except in the sensor blob (region 0x50), where the
Z 7II declaration (`SENSOR_BLOB_Z7II`) puts the black levels and the version byte at the
Z 7II's offsets.

The MIPU stream page and the DRAM floor are machine settings (`expeed_mem` in
`qemu/mipu_model.h`, set from the body table at machine init); the MIPU and IIP models used
to have the Z 6II values built in.

## Unpack

You need the Z 7II update `Z7_2_0170.bin` from Nikon's download centre, and `Firmware.cs`
for the XOR tables (inside the Docker image it is at the default path):

```sh
python3 scripts/unpack_fw_update.py --model z7ii [--firmware-cs PATH/Firmware.cs] -o out Z7_2_0170.bin
```

This writes `out/eg1840_mas_01700` and `out/eg1840_sla_01700`. Like the Z 6II files, they
must not be shared or committed.

## Build on macOS

The build runs natively on macOS (tested on Apple Silicon, macOS 15, Homebrew); no Linux VM is
needed. With Homebrew's `glib`, `pixman`, `ninja`, `pkgconf`, `jpeg-turbo`, `sdl2` and
`python@3.12`, and a QEMU 9.1.0 source tree (the release tarball; its `roms/` sources are not
needed):

```sh
tar -xJf qemu-9.1.0.tar.xz --exclude 'qemu-9.1.0/roms/*/*'
QEMU_PYTHON=$(brew --prefix)/bin/python3.12 ./qemu/apply_and_build.sh "$PWD/qemu-9.1.0"
qemu-9.1.0/build/qemu-system-arm -machine help | grep Nikon
```

`apply_and_build.sh` edits the meson files with `awk` (no GNU `sed -i`), takes the configure
Python from `QEMU_PYTHON`, and uses the build's own `meson` when it has to reconfigure.
The displays on macOS are `cocoa` and `sdl` (no GTK): pass `cocoa` where the Linux
instructions say `gtk`.

`drive_poweron.py` needs no GNU tools on macOS: without `arm-none-eabi-as` it assembles its
payload with LLVM's `llvm-mc` and `llvm-objcopy` (Homebrew `llvm`, found through
`brew --prefix llvm`), and without `gdb-multiarch` it runs its timeline with
`scripts/emu/rsp_gdb.py`, which speaks the GDB remote protocol to QEMU's gdbstub directly.
`fe_raw.py` needs `rawpy` (`pip install rawpy numpy`).

## Run

```sh
# the sensor scene: a Z 7II NEF (8288 x 5520)
NEF=PATH/TO/a_Z7II_picture.NEF
# the firmware's default settings, once
NEF=$NEF MODEL=z7ii QEMU=qemu-9.1.0/build/qemu-system-arm scripts/emu/default_settings.sh
# boot, power on, and keep the window
NEF=$NEF MODEL=z7ii QEMU=qemu-9.1.0/build/qemu-system-arm scripts/emu/run_emulator.sh cocoa
```

`run_emulator.sh none OUTDIR --end-shot OUTDIR/end.png` runs headless and saves the panel at
the end. `default_settings.sh` dumps the Z 7II settings store (0x84000 bytes at 0xb2551000)
to `out/default_settings_store_z7ii.bin`. With `MODEL=z7ii`, `run_emulator.sh` stores none of
the Z 6II's InfoData keys over it unless `SETTINGS` names them: the keys resolve to cells of
the Z 7II's persistent image, but their meaning is not checked.

On macOS the memory card image needs `mkfs.vfat` (Homebrew `dosfstools`); without it, run with
`CARD=0`, as for the milestones below, or put a card image at `OUTDIR/card.img` beforehand:
the MBR from `make_sd_image.py` (`mbr()`, partition at sector 8192), the partition attached
with `hdiutil attach -imagekey diskimage-class=CRawDiskImage -nomount` and formatted with
`newfs_msdos -F 32` on its first slice.

The machine can also be started by hand, for example to stop at the T-Kernel idle loop:

```sh
python3 scripts/make_flash_image.py --image out/eg1840_mas_01700 -o out/flash.img
Z6II_FLASH=out/flash.img qemu-system-arm -M z7ii -display none -serial null \
    -icount shift=3,sleep=off -d guest_errors,unimp
```

## Milestones

Each with the evidence that shows it (firmware C 1.70, the master and the slave, synthetic
banks, no card unless said).

1. **Machine and memory map.** `-machine help` lists
   `z7ii  Nikon Z 7II: Expeed master (eg1840_mas), boots from reset`. With the Z 6II map the
   master wrote about 242,000 times into unmapped 0x50000000..0x502fffff; with the Z 7II map
   `-d guest_errors` shows no stray DRAM access, only `gic_cpu_read: Bad offset 10` (also on
   `z6ii`).
2. **Boot from reset to the RTOS idle loop.** Both master cores reach the T-Kernel idle loop
   0x10107060..0x10107094; the power-on driver's hardware breakpoint at 0x10107074 hits on a
   master core at the 10 s pause.
3. **LLI window.** Without the slave the master's only invalid accesses are reads at
   0x460f0000/4 and 0x460fff00/4, the slave's 0xc60f0000 and 0xc60fff00 blocks (its
   scatter-load table), and, after the power-on, about 447,600 word writes into
   0x40010000..0x4013a2dc (0x40010000..0x400a5fff twice): all in the window at 0x40000000 that
   shows the slave's 0xc0000000, so the window base is the Z 6II's. The Z 6II master alone makes
   only the matching reads (0x470f0000, 0x470fff00) and none of these writes, so what the Z 7II
   writes there is not known yet.
   With `Z6II_SLAVE` they go away and stderr shows `z6ii: slave cluster up from ...`.
4. **RTOS and tasks.** At 9 s the task control block table (pointer at 0xb18ad81c, stride 0xd8)
   holds 275 tasks, 267 waiting and 8 dormant, the first named `InitTask`.
5. **Power-on.** `t= 10.0s  power-on ran and returned`: the device-state machine
   0x10204bda with the object 0xb1818bd0 and event {1, 1, 2}.
6. **Display and GUI.** One virtual second after the power-on the panel shows the shooting
   screen (exposure mode, `S`, `MF`, white balance `A1`, `FX`, `NORM` and image size, metering
   icon), drawn by the GUI through the display engine model.
7. **Ex MCU status.** The mode dial field of the status frames (+0x0f) shows on screen: `A`
   with the plain frames, `M` with `run_emulator.sh`'s 0x0f=03.
8. **Settings store.** At 20 s the settings image header at 0xb25753e4 reads
   {0x18d80, 0x14}, the size and version of the static record table; with the journal
   `make_flash_image.py --settings-dump` builds from that dump, the firmware boots to the same
   screen.

9. **The error dialog's cause.** The GUI picks message 0x96 ("Error. Turn camera off and then
   on again.") at 10.26 s. It comes from the sensor driver's check of the sensor blob's
   version: the Z 7II code at 0x10305dac reads blob bytes +0xbe014/+0xbe015 and wants
   `v = b0 << 4 | b1 >> 4` to be at least 0x150 with `v >> 4` equal to 0x15 (0x150..0x15f),
   where the Z 6II (0x10302048) reads +0xce014 and accepts the same range (written there as
   `v > 0x130` and `v >> 4 == 0x15`). The Z 6II blob's bytes land elsewhere in the Z 7II
   layout, so the version read as 0. With the version byte 0x15 at +0xbe014 the dialog is gone.
10. **Live view.** After that the panel showed a green frame: the Z 7II MIPU programs its
    stream addresses (+0x488..+0x4a4) with 0x40000000/0x40008000, where the Z 6II uses
    0x80000000/0x80008000, so the MIPU and IIP models took the stream for a DRAM buffer. With
    the stream page and the DRAM floor per body the scene shows, with a magenta cast; with the
    black levels at the Z 7II's blob offset (table at +0xaf440, read by 0x10301b56; Z 6II
    +0xc8e00, 0x102fe43c) it shows in its colours. At 22 s the panel shows the scene, the
    shooting screen, 1/30 s and ISO 100 or 140 (it differs between runs of the same setup).

## Open differences

- **Capture: why the release is refused.** With a FAT32 card, `Z6II_KEYS="shift@24/3,s@25/1"`,
  `HANDOVER=25` and a settings dump, `z6ii` writes `DCIM/100NZ6_2/DSC_0001.JPG`; `z7ii` mounts
  the card and makes `NIKON001.DSC`, `DCIM` and `NIKON/Z_7_2`, but the full press starts no
  still sequence at all (no sensor command between 24.06 s and 27.03 s). The chain, from the
  release down, each step with run-time evidence on both bodies:
  1. The release controller (Z 6II 0x1022c28a, Z 7II 0x1022c40e, same code) asks
     0x10229c96 / 0x10229e1a for a "release allowed" flag (Z 6II 0xc1869788, Z 7II
     0xb1869878): 1 on the Z 6II, 0 on the Z 7II at 24.9 s, so the Z 7II takes the branch that
     returns without starting a capture (coverage of the first 5 ms after the full press: 3848
     new code blocks on the Z 6II, 196 on the Z 7II).
  2. The flag is 1 when no bit of a "blocking conditions" bit set (descriptor 0xb1869898, 124
     bits) is also in a mask (descriptor 0xb18698a0). At 24.0 s and 24.9 s the Z 7II set has two
     bits more than the Z 6II's: condition 0x2e and condition 0x61, both in the mask.
  3. Conditions are set or cleared through 0x10227542(id, ok) (Z 7II). Condition 0x61 is
     cleared from the payload of event 0x043a002d (Z 6II at 10.2122 s: first word 0x78 = 120,
     the remaining-shot count of the 1 GiB card); condition 0x2e from the same card state.
     On the Z 7II that event comes only with a zero count, so both stay set.
  4. The count (property record 0x105, Z 6II 0xc1878184, Z 7II 0xb1878274; written by
     0x106af220 on the Z 6II at 10.2126 s, never after 10.10 s on the Z 7II) is posted by
     0x1050c066 (Z 7II 0x105093aa) only if 0x104992f4 (Z 7II 0x104969d4) finds both card slot
     objects ready (field +0x38).
  5. The second slot's object (Z 7II at VA 0x159f16e0) gets +0x3c = 1, +0x38 = 0 at 10.2416 s from
     0x104940a4, which then sends request {4, slot} to the card task through 0x10482e72 and waits.
     On the Z 6II the same request (0x10485792) is answered within 0.3 ms (the task's
     message handler 0x1048551c runs once, at 10.2120 s) and the object becomes +0x38 = 1. On the
     Z 7II the handler (0x10482bfc) never runs in the whole run, so the slot stays busy, the
     shot counter stays empty and the release is refused. The code on that path is identical
     on both bodies; what the Z 7II card task waits for instead is the next thing to find.
  The sensor blob does not take part: on `z6ii`, leaving out its readout, timing, gain or
  mode command tables keeps the counter at 120; so do `SLAVE=0` and booting without a
  settings dump.
- **Auto exposure.** Where `z6ii` shows ISO AUTO 560 and the shots left, `z7ii` shows 100 (140
  in some runs) and, after a half-press, 1/8000 s and ISO 25600: the scene is never scaled.
  The Z 7II sensor speaks the same SPI frames as the IMX410 (0x81, register address
  high/low, data), but a different register set. Both drivers build the frames from the same
  parameter block (Z 6II 0xc18a7694, Z 7II 0xb18a769c; on the Z 7II the builder 0x102fe1ea gets
  it in r1), at the same block offsets:

  | block field | Z 6II register (0x102fae98) | Z 7II register (0x102fe1ea) |
  |---|---|---|
  | +0xac, 14 bits: shutter (SHR) | 0x0005/6 and 0x000b/c | 0x0007/8, after 0x0003/4 = {0, mode byte & 0xe0} |
  | +0xb4, +0xb6, 12 bits each: gain codes | 0x003d..0x0040 | 0x001d..0x0020 |
  | +0xb8, +0xba, 12 bits each: gain codes | 0x0047..0x004a | 0x0893..0x0896 |
  | +0xbc | 0x05e1 (3: high conversion gain) | 0x059c |
  | +0xbd | 0x05e2 | 0x041f |
  | +0xbe | 0x05a6 | 0x05e5 |
  | +0xbf | 0x05a8 | 0x0880 |
  | +0xc0 | 0x041f | 0x0885 |
  | +0xc1 | 0x05f7 | 0x0881 |
  | +0xc2 | 0x05f8 | 0x0056 (value << 4 & 0x30) |
  | +0xc3 | 0x0424 | |
  | +0xc4 | 0x0055 | |

  At run time the Z 7II writes these registers (143 frames to 24 s), all with 0 apart from
  SHR = 2: the block is filled from the blob's timing and gain tables, which are empty in the
  Z 7II declaration. Reg 0x08a7 = 0/1 comes from a literal (0x102fe62e). The mode command sets
  are sent by 0x102fe574 from blob +0xcadd0 (record (a * 0xaf + m) * 32 + k * 8, with a = 1
  when the request's first byte is 1, m its byte +0x74 and k 0..3 from its byte +0x8c; lengths
  at +0xcd9a0), other command sets from blob +0xbf180..+0xcad90 (literal
  table 0x102fe510..0x102fe570); with zeros nothing is sent, so no command selects a still
  readout (in the capture run 0x102fe574 is not called at all up to 35 s, since the release
  is refused first). Porting the exposure therefore needs the Z 7II blob's timing and gain tables (and
  a register that marks a still, which the IMX410 model takes from register 0x0001 of the
  synthetic Z 6II mode commands) declared first; the sensor model's register map is then the
  table above.
- **Sensor blob.** Only the version byte and the black levels are at Z 7II offsets. The other
  tables were matched in the code but still hold nothing (see the addresses page): timing,
  gain codes, channel trims, readout modes and the mode command sets (blob +0xcadd0, see
  above). The firmware's own size tables give the Z 7II readout geometry: 0x119815d8 holds
  8344 x 5672 and 8288 x 5520 where the Z 6II's 0x11991f2c holds 6104 x 4222 and 6064 x 4040
  (the Z 6II synthetic full-frame readout is 6104 x 4040, so the Z 7II one would be 8344 x
  5520). Live view reads readout records 20 and 21 on the Z 7II (22 and 23 on the Z 6II); the
  still path reads no readout record on the Z 6II.
- **Parameter banks.** Region places are the Z 7II's; regions 0x13, 0x15 and 0x1c are read at
  the same offsets on both bodies (run-time watch to 25 s); regions 0x23 and 0x24 differ in a
  few fields.
- **Writes into 0x40010000..0x4013a2dc** without the slave (milestone 3): not explained.
- **`programs/`.** The firmware calls and the status words were matched (addresses page), but
  the headers still hold the Z 6II values; the DOOM demo's memory is not ported. The Z 6II
  payload area 0xd0000000 is Z 7II DRAM; the power-on payload uses the top 0x400 bytes of the
  boot block instead (VA 0x1001fc00, see the addresses page).
- **The `z6ii` machine is unchanged.** With `Z6_2_0170.bin`, the slave, no card and no settings
  dump, `MODEL=z6ii run_emulator.sh none` reaches live view at 22 s, and the panel and the run
  log are identical to a build of the machine before the body table and the per-body memory
  windows.
