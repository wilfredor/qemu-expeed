# The Z 7II machine (`-M z7ii`)

The Nikon Z 7II is built like the Z 6II: two Expeed 6 SoCs, the same peripherals, a 45.7 MP
sensor in place of the 24.5 MP one. The `z7ii` machine is the `z6ii` machine with the master's
memory map and the few firmware addresses the models read taken from the Z 7II's firmware
C 1.70 (`Z7_2_0170.bin`, master `eg1840_mas_01700`, slave `eg1840_sla_01700`).
Where each address comes from is in [Z 7II addresses](z7ii_addresses.md).

Status: the firmware boots from reset, starts the RTOS and its tasks, takes the power-on
event, shows live view of the scene with the shooting screen over it, and a shutter press
writes `DCIM/100NZ7_2/DSC_0001.JPG` (8256 x 5504, `NIKON Z 7_2`), or with `QUALITY=raw`
`DSC_0001.NEF` (8288 x 5520, 14 bits, lossless compressed), or with `QUALITY=raw+jpeg` both
(see [Image quality](#image-quality)).

## What differs from `z6ii`

The two machines share every source file; `qemu/z6ii.c` holds a table of the bodies
(`ExpeedModel`, declared in `qemu/expeed6.h`) and registers one machine type per entry.

| | `z6ii` | `z7ii` |
|---|---|---|
| machine description | Nikon Z 6II: Expeed master (eg1850_mas) | Nikon Z 7II: Expeed master (eg1840_mas) |
| master DRAM | 0x80100000..0xffffffff | 0x50000000..0xffffffff, and 64 KiB at 0x40000000 |
| DualEngine ring without a slave | RAM at 0xc7ef0000 | RAM at 0xb7cf0000 |
| RTOS memory the DMA models keep out of | 0xc1800000..0xc6100000 | 0xb1800000..0xb5f00000 |
| sensor parameter block the sensor model peeks at | 0xc18a7694 | 0xb18a769c |
| sensor registers the sensor model reads (`SensorRegMap`) | IMX410: SHR 0x0005, gains 0x003d/0x003f/0x0047/0x0049, conversion gain 0x05e1 | SHR 0x0007, gains 0x001d/0x001f/0x0893/0x0895, none; ISO 64 is unity gain |
| the slave's LLI window at 0x40000000 shows the master's | 0xc0000000 | 0xb0000000 |
| the master's LLI DMA windows 0 to 3 (bus address, size) | 0, 0x04000000, 0x08000000, 0x10000000; 64, 64, 128, 128 MiB | 0, 0x08000000, 0x10000000, 0x18000000; 128 MiB each |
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
places. Their contents are the Z 6II's, except in the sensor blob (region 0x50), which has its
own declaration (`SENSOR_BLOB_Z7II`, see [Sensor blob](#sensor-blob)).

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
to `out/default_settings_store_z7ii.bin`. `run_emulator.sh` stores the same InfoData keys over
it as for the Z 6II (clock, exposure mode, 0x057a and the others in the script): each of the 16
keys has the same flags, size, page key count and default value in both images' descriptor
tables (Z 6II 0x1190b944, Z 7II 0x118fb024). With the clock keys alone a release ends in "Error.
Press shutter-release button to reset." on both bodies; the clock keys and 0x057a=1 are enough
for a picture on the Z 6II. `SETTINGS=` turns them off. `QUALITY=raw` or `QUALITY=raw+jpeg`
adds the image quality key to them ([Image quality](#image-quality)); unset, the firmware's
default (JPEG Normal) stays and the flash image is the same as before the option.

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
11. **Card slot.** The second card slot's request {4, slot 1} goes from the card task
    (0x10482ffc) to the slave as an inter-engine message (module 8, command 3, through
    0x10388666; Z 6II 0x1038aa6e), and the slave's answer (message 0x42070001) runs the
    handler 0x10482bfc (Z 6II 0x1048551c). The slave never got the message: the slave reaches
    the master's ring through its LLI window at 0x40000000, which shows the master's
    0xb0000000 on the Z 7II (the slave images' window tables, Z 7II 0x1087100c and Z 6II
    0x10870bd8, pair the slave's 0x40000000 with 0xb0000000 and 0xc0000000 and name the rings
    0xb7cf0000 and 0xc7ef0000), where the machine had the Z 6II's 0xc0000000. With the window
    per body the slave receives the request at 10.2220 s (Z 6II 10.2119 s), the handler runs
    at 10.2230 s, the remaining-shot record 0x105 (0xb1878270) holds 67 from 11 s on, the
    "release allowed" flag 0xb1869878 is 1 at 24.9 s, and the blocking set 0xb1869898 has
    conditions 0x2e and 0x61 clear: its four words at 24.9 s ({0, 0x000a0000, 0, 0}) and its
    mask's equal the Z 6II's.
12. **Settings keys.** With the slot ready but no InfoData keys, a release ended in "Error.
    Press shutter-release button to reset." with no file, as `z6ii` does without them (Z 6II
    bisection: clock keys alone fail, clock keys and 0x057a=1 write a JPEG). With
    `run_emulator.sh`'s keys the Z 7II starts the still sequence at the same time as the Z 6II
    (the sensor's still command at 25.0146 s, Z 6II 25.0133 s) and returns to live view.
13. **Sensor exposure.** With the blob's timing, gain and mode command tables
    ([Sensor blob](#sensor-blob)) the driver fills the parameter block: in live view at 24.9 s
    +0x94 = 2556 lines, +0x9c = 470 counts a line, +0xa0 = 5190 ns, SHR 641, gain codes 0x0f74;
    for the release it sends `0001 01`, SHR 0x0b85 and gain codes 0x0f7c (ISO 2000 over the ISO
    64 unity gain), then `0001 05` at 25.1494 s. The sensor model reads these through the Z 7II
    register map (`sensor_map_z7ii` in `qemu/sensor_model.c`); the panel's exposure indicator
    sits at 0 after the half-press.
14. **Picture.** The front end's still output (8288 x 5520, 12 bits) is split by columns: 2816
    go to the master's DRAM and 5472 through LLI DMA window 2 to the slave (bus 0x12d0b080,
    pitch 12432). The master's window table (Z 7II 0x12444444, Z 6II 0x1244c0c4) gives windows
    0 and 1 128 MiB each on the Z 7II (64 MiB on the Z 6II), so windows 2 and 3 start at bus
    0x10000000 and 0x18000000; with the Z 6II layout the slave's half went through window 3 to
    the slave's 0xc2d0b080.., over memory in use there (the slave's stack pointer was
    0xc3f56f98 when it stopped with "Illegal AArch32 mode switch" at 25.1457 s). With the
    per-body layout it lands at the slave's 0xbad0b080..0xbee7d180, inside the slave's
    0x83900000..0xbee86000 zero-initialised region (Z 6II: 0xbbb15cc0 in
    0x82500000..0xbe404000). The card then gets
    `DCIM/100NZ7_2/DSC_0001.JPG`, 15,088,900 bytes: `exiftool` shows Model `NIKON Z 7_2`,
    8256 x 5504, 1/125 s, ISO 2000, quality Normal, and the picture is the scene, whole. One
    JPEG codec job is cut to its destination (`expeed6.jpegco: 19135442-byte stream cut to the
    14768640-byte destination` on stderr, not seen on `z6ii`); the main image in the file is
    14,495,423 bytes and decodes without errors.
15. **NEF.** With `QUALITY=raw` (key 0x0501 = 1) the same release writes
    `DCIM/100NZ7_2/DSC_0001.NEF`, 54,930,034 bytes, and the panel shows `RAW` and 11 shots left
    (67 with JPEG Normal). `exiftool`: Model `NIKON Z 7_2`, Quality `RAW`, NEF compression
    Lossless, the raw image in SubIFD1 (8288 x 5520, 14 bits, Nikon NEF Compressed, one
    49,943,154-byte strip) with NikonNEFInfo (0xc7d5, 448 bytes) in the same IFD as in the
    sample NEF from a real Z 7II, an 8256 x 5504 JpgFromRaw preview in SubIFD0 that decodes,
    1/125 s, ISO 2000. LibRaw (`rawpy`) opens it: raw 8288 x 5520, black 1008 on the four
    channels, white 16383, RGBG pattern. The raw data is the scene: every pixel is the sample
    NEF's (black-subtracted) times 1.2578, within 0.53, so the two column halves (master and
    slave) join with no seam; the factor comes from the sensor model's exposure (1/125 s
    ISO 2000 against the scene's 1/8 s ISO 100 is 1.28; SHR and the gain codes give 1.2578).
    No JPEG codec job is cut. `QUALITY=raw+jpeg` writes a NEF with the same raw data (158 bytes
    of metadata differ) and `DSC_0001.JPG` (Quality Normal, 15,084,196 bytes, with the same cut
    message as milestone 14); with key 0x0502 = 0 as well the JPEG is Fine,
    28,370,262 bytes, and nothing is cut.

## Image quality

The quality is InfoData key 0x0501, the JPEG compression key 0x0502. Page 5 is one of the
persistent pages kept in six copies (Z 7II bank table at 0xb18716d0: copies from 0xb2575bcc,
0x248 bytes apart); the cell the getter (0x101017d8) reads and `settings_region.py` writes is in
the first copy. Same descriptor index, type, size and default (3 and 1) in both images; the Z 6II
cells are 0xc2561cd0 and 0xc2561cd4. At 10.06 s a batch setter (0x1026bb9e, 186 keys) copies
them into the shooting state page 0x16, 0x0501 to 0x161a and 0x0502 to 0x1619, by the rule tables
that pair them (Z 7II 0x118ec46c and 0x118ec3f4, Z 6II 0x118fcd8c and 0x118fcd14, each
{0x1b0c, persistent key, state key}). Around the release (24.95 s to 25.74 s) the getter reads
0x161a and 0x1619 38 times each, 0x0501 and 0x0502 9 times each, all through the same key-list
readers; the quality branches found in the code (below) test the state keys.

| 0x0501 / 0x161a | file | | 0x0502 / 0x1619 | JPEG |
|---|---|---|---|---|
| 0 | NEF + JPEG | | 0 | Fine |
| 1 | NEF | | 1 | Normal |
| 3 | JPEG (default) | | 2 | Basic |

Evidence: the getter of PTP property 0x5004 (image quality; Z 7II 0x104c94ba, Z 6II 0x104cc012)
turns 0x161a = 1 into code 7 (NEF), 0 into 8, 10, 12 (NEF + Basic, Normal, Fine) and 3 into 0, 2,
4 (Basic, Normal, Fine) by 0x1619 = 2, 1, 0; the
maker note's quality string (written on the slave, Z 7II 0x1013dd76, Z 6II 0x1013e192; the master
has the same code at 0x104f82d2 and 0x104fae26) is `FINE`, `NORMAL`, `BASIC` for 0, 1, 2 in byte
+0x21f of the shot record, 1 in it at run time with the default; and the runs above: 0x0501 = 1
sets 0x161a = 1 and writes a NEF only, 0 writes both, 0x0502 = 0 makes the JPEG Fine. 0x0c02 is
read at the release, but not for the quality; 0x4805 is not read through the getter from 24.95 s
to 25.74 s. Only the first copy of page 5 is written; the other five keep the default.

## Sensor blob

`SENSOR_BLOB_Z7II` declares the tables the Z 7II driver reads, at the offsets matched against
the Z 6II code (see the addresses page). The values are synthetic: the Z 6II's where the code is
the same, the Z 7II's geometry and ISO steps from its own firmware, zero where the meaning is not
known.

| table | offset | values |
|---|---|---|
| version | +0xbe014 | 0x15 |
| black levels | +0xaf440 | 1008 |
| readout records, stride 0x50, width +0x12, height +0x1a | +0xfa0 | records 0..7: 8344 x 2 and 8344 x 5672 in turn, as the Z 6II's full-frame pairs; live view's records 20 and 21 zero |
| timing, mode << 6 + rate << 4: line length +2/+4, lines +6, width +8, offset +0xc | +0xbe0c0 | 15 modes x 4 rates; modes 0..3 911 counts, 4..14 470 counts, 5902 lines (5672 + the Z 6II's 230 lines of blanking), 8344 pixels, offset 532 / 374 counts |
| gain codes, 4 bytes a step (two codes) | +0xbe480; mode 3 reads one entry at +0xbe4ac, not indexed by step | steps 0..8 = ISO 64, 100, 200 .. 12800 (step table 0x12062b0c: 13, 15, 18 .. 36 thirds of an EV over ISO 3.125); G = ISO / 64, code = 4095 (1 - 1/G) up to 3966 |
| channel trims, Q12, 8 bytes a step | +0xbe650; mode 3's one entry at +0xbe698 | 1.0, or the gain a capped code leaves out |
| gain mode bytes | +0xbe4e0, +0xbe500 | zero |
| mode command sets, 0x220 bytes each, one per mode (frame op 2) | +0xbf3b0, lengths +0xc13b0 | `81 00 01 d`: register 0x0001 = d, d = 0 or 1 for the still modes 0..3, 5 for live view (mode 8); lengths (4, 0) |

The still modes are 0..3: frame ops 10 and 11 of the op/mode table 0x12062b30 pick set 0 or 1
for them, as ops 8 and 9 of the Z 6II's table (0x120734a0) do for its modes 0..5. At run time
live view uses mode 8 (from 10.1 s; the Z 6II's 11), the release mode 1 (the Z 6II's 5). Register
0x0001 is the model's still marker, as on the Z 6II; what the Z 7II sensor has at 0x0001 is not
known. The command sets of 0x102fe574 (+0xcadd0, lengths +0xcd9a0; used when the request's byte
+0x21 is 2) and the other op tables (+0xbf180, +0xbf280, +0xc18b0..) stay zero: nothing is sent
from them.

## Open differences

- **NEF on the Z 6II, RAW only.** With `QUALITY=raw+jpeg` the `z6ii` machine writes
  `DSC_0001.NEF` (28,415,663 bytes, 6064 x 4040 for LibRaw, black 1008, white 16383,
  NikonNEFInfo present) and `DSC_0001.JPG`. With `QUALITY=raw` the panel shows `RAW` and 21 shots
  left but live view never starts (black at 23 s, no shutter speed or ISO) and a release writes
  nothing. The sensor commands up to 11.7 s are the same as with JPEG; the
  cause is not known. The Z 7II is not affected.
- **JPEG codec cut, Normal only.** The `jpegco` cut of milestone 14 happens with JPEG Normal
  (alone or with a NEF), not with Fine (28,370,262-byte JPEG, no cut) or with a NEF alone, so
  the 14,768,640-byte destination of the first job depends on the quality, and the model's
  19.1 MB Normal stream is larger than what the firmware allows for Normal.
- **Sensor model.** The exposure comes from SHR and the four gain codes; the gain mode bytes
  (registers 0x059c, 0x041f, 0x05e5, 0x0880, 0x0881, 0x0885, 0x0056) are sent as zero and not
  read. The still marker is register 0x0001 of the synthetic mode command sets.
- **Live view readout records** 20 and 21 are zero; live view runs without them.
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
  windows. With the per-body sensor map, LLI windows and blob: with a FAT32 card,
  `Z6II_KEYS="shift@24/3,s@25/1"`, `HANDOVER=25`, the settings dump and the Z 7II sample NEF as
  the scene, the flash image (md5 96f5e9eb...) and the final panel (md5 f575fa38...) are the
  same as before, and the card gets the same 8,220,246-byte `DSC_0001.JPG`.
  With `QUALITY` unset this still holds after the image quality option (same md5s and file).
