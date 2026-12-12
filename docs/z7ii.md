# The Z 7II machine (`-M z7ii`)

The Nikon Z 7II is built like the Z 6II: two Expeed 6 SoCs, the same peripherals, a 45.7 MP
sensor in place of the 24.5 MP one. The `z7ii` machine is the `z6ii` machine with the master's
memory map and the few firmware addresses the models read taken from the Z 7II's firmware
C 1.70 (`Z7_2_0170.bin`, master `eg1840_mas_01700`, slave `eg1840_sla_01700`).
Where each address comes from is in [Z 7II addresses](z7ii_addresses.md).

Status: the firmware boots from reset, starts the RTOS and its tasks, takes the power-on
event, brings up the display and draws the shooting screen, and then shows
"Error. Turn camera off and then on again." Live view, capture and playback are not reached
yet (see [Open differences](#open-differences)).

## What differs from `z6ii`

The two machines share every source file; `qemu/z6ii.c` holds a table of the bodies
(`ExpeedModel`, declared in `qemu/expeed6.h`) and registers one machine type per entry.

| | `z6ii` | `z7ii` |
|---|---|---|
| machine description | Nikon Z 6II: Expeed master (eg1850_mas) | Nikon Z 7II: Expeed master (eg1840_mas) |
| master DRAM | 0x80100000..0xffffffff | 0x50000000..0xffffffff, and 64 KiB at 0x40000000 |
| DualEngine ring without a slave | RAM at 0xc7ef0000 | RAM at 0xb7cf0000 |
| RTOS memory the DMA models keep out of | 0xc1800000..0xc6100000 | 0xb1800000..0xb5f00000 |
| sensor parameter block the sensor model peeks at | 0xc18a7694 | not located: the model uses its defaults (exposure factor 1, no digital gain) |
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
places, but their contents are still the Z 6II's.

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
`CARD=0`, as for the milestones below.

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

## Open differences

- **The error dialog.** Already at 11 s, with or without the slave, with the synthetic banks,
  with empty (terminated) banks, and with or without the scene. Without any parameter bank
  the display does not start at all. Seen so far: the master drives the sensor on SIO channel 8
  from 10.14 s, then clocks 64 words of zeros and 0x0100 on channel 9 at 10.29 s, a read from a
  device the machine does not model (the Z 6II models only channels 0, 1, 6 and 8); and the Ex
  MCU requests 0x0201, 0x0204, 0x020a, 0x0211, 0x0109 and 0x0301 go unanswered
  (`-d unimp` logs them; answering them with empty blocks stops the display, so they need real
  contents). Which of these the firmware reports as the error is not established.
- **Sensor.** The scene is a Z 7II NEF (8288 x 5520), but the parameter blob (region 0x50,
  0x16e000 bytes on the Z 7II) and the readout tables are the Z 6II's (IMX410, 6104 wide), and
  the sensor parameter block is not located, so exposure and digital gain fall back to 1.
- **Parameter banks.** Region places are the Z 7II's; the field layouts are the Z 6II's.
- **Firmware calls used by `programs/`** (file I/O, audio, codec), the status block address and
  the DOOM demo's memory: not ported. The Z 6II payload area 0xd0000000 is Z 7II DRAM; the
  power-on payload uses the top 0x400 bytes of the boot block instead (VA 0x1001fc00, see the
  addresses page).
- **The `z6ii` machine is unchanged.** With `Z6_2_0170.bin`, the slave, no card and no settings
  dump, `MODEL=z6ii run_emulator.sh none` reaches live view at 22 s, and the panel and the run
  log are identical to a build of the machine before the body table.
