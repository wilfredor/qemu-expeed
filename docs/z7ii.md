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
16. **Ex MCU request 0x0109 (both bodies).** The master sends the Ex MCU request 0x0109
    (command 9, class 1, payload[0] = 2) twice after the power-on, and then waits up to 3 s for
    flag bit 4 (Z 6II 0x1039942a, wait at 0x10399482 on 0xc18682ac; Z 7II 0x10397022, wait at
    0x1039707a on 0xb186832c). The bit is set for event 0x03030001 (Z 6II callback 0x10396b6a,
    from the Ex MCU event dispatcher 0x10241c8c), which a class 2 command 9 block with
    payload[0] = 3 raises. The Ex MCU model had no answer for 0x0109, so only the 9:3 blocks
    `run_emulator.sh` pushes every 2 s ended the waits: the second request (Z 6II 11.84 s) waited
    until 13.60 s. The waiting task also runs a 60-entry work queue (Z 6II 0xc23d9f14, items of
    0x5c bytes, put 0x10225714); from 12.85 s it is full of 16 ms ticks and new items are
    dropped. When the wait ends, the event 0x04190042 callback posts the item 0x10316370, which
    raises event 0xc and moves the live view state (byte 0xc1868a71) from 6 to 8. On the Z 6II
    with `QUALITY=raw` that post came at 13.600884 s, while the queue was still full, and was
    dropped (47 drops from 12.85 s, the last one that item); with NEF + JPEG it came 0.7 ms
    later, after the queue had started to drain. The state stayed 6, the IPU's per-frame jobs
    (0x9100/0x3100) and the MIPU were never started: black panel, no shutter speed or ISO, and a
    release with nothing written. The Ex MCU model (`expeed6_sio.c`, `exmcu_cmd9_reply`) now
    answers 0x0109 with payload[0] = 2 by that block, as it answers the lens requests; the
    requests are acknowledged at once (Z 6II 10.07 s and 10.39 s). The Z 6II then writes
    `DSC_0001.NEF` with `QUALITY=raw`: 28,415,663 bytes, 6064 x 4040 for LibRaw, black 1008,
    white 16383, NikonNEFInfo (0xc7d5) present, raw data identical to the NEF of
    `QUALITY=raw+jpeg`. The other runs keep their outputs (see the last item of
    [Open differences](#open-differences)).
17. **JPEG size priority and the codec's tables (both bodies).** The slave encodes each JPEG in
    a loop (Z 7II 0x100b1c3a, Z 6II 0x100b1c42): set up the codec job (0x10095e58), start it,
    wait, then the step (0x100b1aca) passes the length the codec returns (0x24072020) to the
    rate controller (0x1012f542), which accepts it or picks a new quantisation scale for
    another pass. The request holds a target, an upper and a lower bound; the tables are the
    standard luminance and chrominance tables times scale / 65536, rounded, 1..255 (0x1012f562).
    The bounds are checked at 0x1012f2fa (at most 30 passes); a retry's scale is the last
    scale times a factor from the length / target ratio (0x1012f5a2: 32 times the ratio looked
    up in the table 0x101ef740 of {x, factor / 256} pairs; 14,768,640 / 11,360,256 gives 41,
    factor 397, and 0x10a3 becomes 0x19cc, the second pass's scale at run time). The
    job's destination size (64 bits at job +0x68) goes to register 0x458 in 512-byte units
    (setup at 0x10096040; 0, no limit, without a size or with the flag that sets 0x404 bit 1).
    Values at run time (Z 7II, release at 25 s):

    | stream | target | lower, upper | destination (0x458) |
    |---|---|---|---|
    | 8256 x 5504 Normal | 11,360,256 (w h / 4) | 9,074,892, 14,755,020 | 14,768,640 (0x70ad) |
    | 8256 x 5504 Fine | 22,720,512 (w h / 2) | 18,171,972, 29,532,228 | |
    | 1620 x 1080 Normal | 437,400 | 349,407, 568,107 | 568,832 (0x457) |
    | 640 x 424 Normal | 67,840 | 54,192, 88,112 | 88,576 (0xad) |

    The upper bound minus the lower is half the target, and the destination is 1.3 times the
    target rounded up to 512 bytes (Z 6II 6048 x 4024 Normal: 0x3c59, 7,909,888 bytes). The cut
    of milestone 14 is the first main-image pass (scale 0x10a3) running past that
    destination; the model returns the destination size as the length, the step finds it above
    the upper bound and the second pass (scale 0x19cc) fits. With Fine the first pass fits
    (26.7 MB) and is kept.
    The codec model took the four 64-byte tables at 0x24072100 for zigzag order; they are row
    by row: the first main-image pass loads luminance `1 1 1 1 2 3 3 4 / 1 1 1 1 2 4 4 4 / ..`
    and chrominance `1 1 2 3 6 6 6 6 / 1 1 2 4 6 6 6 6 / ..`, the rows of the standard tables
    (16 11 10 16 24 40 51 61 ..; 17 18 24 47 99 ..) times 0x10a3 / 65536; and the DQT of the
    JpgFromRaw preview in a NEF from a real Z 7II, put back in row order, is the same standard
    tables at half scale. The model (`jpeg_model.c`) now takes them row by row. The Huffman
    tables of that real preview are the standard ones, as the model's (libjpeg defaults).
    Every JPEG changes size: on the Z 6II baseline the main image is now one pass of
    7,216,348 bytes and `DSC_0001.JPG` 7,882,121 bytes (8,220,246 before); the flash image and
    the panel md5s stay the same. On the Z 7II the first Normal pass is still 18,616,050 bytes
    (19,135,442 before), the second 13,860,510, and `DSC_0001.JPG` 14,549,305 bytes. The
    first pass is too large for the picture, not for the codec: the real preview decoded and
    encoded with the first pass's tables (libjpeg, 4:2:2, standard Huffman tables) is
    8,233,866 bytes, the emulated `DSC_0001.JPG` decoded and encoded the same way 16,036,175
    (the preview was already quantised, so the camera's own picture would be somewhat larger
    than that). Fine with key 0x0502 = 0 gives a 27,851,162-byte JPEG, nothing cut.
18. **Gain mode registers (read, not filled).** The gain mode fill reads the blob bytes into
    block fields +0xbc..+0xc2, and frame op 4 sends them with the gain codes (Z 7II 0x102fe2e4,
    commands `81 hh ll data`, lengths 7, 4, 4, 4, 4, 5, 4, 7, 0):

    | register | field | Z 7II byte (0x103059ac..0x10305bee) |
    |---|---|---|
    | 0x001d..0x0020 | +0xb4, +0xb6 | gain codes, pair 1 |
    | 0x0056 | +0xc2 | (+0xbe520 << 4) & 0x30 (0x10305804) |
    | 0x041f | +0xbd | pair 1 bucket: +0xbe4e6..e9 (s = 0), +0xbe4ea..ed (s = 1) |
    | 0x059c | +0xbc | (+0xbe4e0+s & 0x7f) << 1, ORed with (s = 0: +0xbe4e2 / +0xbe4e3, s = 1: +0xbe4e4 / +0xbe4e5) << 4 by the first threshold |
    | 0x05e5 | +0xbe | +0xbe4ee+s, or +0xbe4f0+s when the block's mode byte is 8, 9, 10 or 12 |
    | 0x0880 | +0xbf | +0xbe500+s2 ORed with the threshold byte (+0xbe502..505) << 1, (+0xbe506, or +0xbe507 when block byte 3 is 2) << 2 and +0xbe508 << 4 |
    | 0x0881 | +0xc1 | +0xbe512+s2, or +0xbe514+s2 in modes 8, 9, 10, 12 |
    | 0x0885 | +0xc0 | pair 2 bucket: +0xbe509..50c (s2 = 0), +0xbe50d..510 (s2 = 1), ORed with +0xbe511 << 5 |
    | 0x0893..0x0896 | +0xb8, +0xba | gain codes, pair 2 |

    The pair's gain is the smaller of its two codes. The bucket thresholds are 0x8d9, 0xcd0,
    0xf00 (2265, 3280, 3840) with s = 0 and 0x349, 0xa50, 0xd7a (841, 2640, 3450) with s = 1;
    the first one also picks the 0x059c and 0x0880 threshold byte. The selector 0x103067aa
    takes the exposure's {x, y} (y / x is the EV over ISO 3.125; the ISO step table holds thirds
    of it)
    and returns y >= 21 x / 3: s = 1 from ISO 400 (21 thirds) on. The Z 6II's selector
    0x10302ad6 is the same with 24 thirds, ISO 800, which is where the Z 6II blob's bytes turn
    0x05e1 into 3, the high conversion gain the sensor model reads (s = 1: +0xce6a1 | +0xce6a3 << 1
    | +0xce6a4 << 2 = 3), and where the Z 6II gain law drops from 4.484 to 1.761. Pair 1 takes
    s from the exposure the driver adjusts (0x103008a8), pair 2 (s2) from the block's own
    (+4, +8). At run time (Z 7II, default run) x = 192: live view y = 960 (ISO 100) and 1275
    give s = 0 with codes 0x05c1 and 0x0cb6, then y = 1774 gives s = 1 with codes 0x0f74; the
    release has y = 1792 (ISO 2000), codes 0x0f7c and mode byte 5 (live view 0xb), so the mode
    bytes 8, 9, 10, 12 are not used there; fields +0xbc..+0xc2 are all zero, as the blob is.
    The bytes themselves are calibration data of the camera's blob, not in either firmware image
    (the Z 6II blob's byte strings do not occur in them), and the Z 7II's register layout differs
    from the IMX410's (0x05e1 / 0x05e2, 0x05a6, 0x05a8, 0x041f, 0x0424, 0x05f7 / 0x05f8, 0x0055
    on the Z 6II, from 0x102faf70). So the blob keeps them zero and `sensor_map_z7ii` has no
    conversion gain register: nothing in the images gives the Z 7II's bit meaning or its
    conversion gain factor. The thresholds with s = 1 (from 841, an analog gain of 1.26) suggest
    smaller codes from ISO 400 on, as on the Z 6II from ISO 800, but the synthetic gain law
    (G = ISO / 64) stays as it is.
19. **Live view readout records.** The readout record a frame request uses is the one its
    op/mode index (0x102ff282; Z 6II 0x102fbd00) names through the identity table 0x12062cc9
    (Z 6II 0x12073695). Op 1 of 0x102ff398 (Z 6II 0x102fbe6c) passes it to 0x102fefc0
    (Z 6II 0x102fbbec), which copies it to the sensor interface through 0x10295c10: halfwords
    +0x12..+0x1a (Z 6II +0x10..+0x18) to 0x20061234..0x2006123c, the other fields to
    0x20061224..0x2006128c (through 0x102959ac as well), byte +6 to the timing lookup. The query
    0x10305fc0
    (Z 6II 0x103022d0, called through 0x102da580 from 0x1026f548) returns +0x1c, +0x18, +0x2a,
    +0x28, +0x1a, +0x1f, +0x20 (Z 6II two bytes earlier) and the timing record's bytes
    +0xa/+0xb. Run-time probes: photo live view reads records 20 and 21 from 10.12 s
    (Z 6II 22 and 23), and both bodies read record 26 once at 10.28 s; the Z 6II reads its
    records 23 width 2034 (+0x10) and height 1342 (+0x18), and its query returns 1342 as the
    height. The front end's live view input is not taken from the record: with records 20 and
    21 zero the Z 7II firmware programs FE 0x1d00/0x1d04 with 2760 x 918 (output B 1380 x 918),
    the Z 6II 2020 x 1342 (1514 x 1006). Both come from the firmware's front end table, entry 0
    of the descriptor {0x119b6afc, 6} at 0x119ba12c (Z 6II {0x119c7484, 5} at 0x119caa20,
    entries 0x178 bytes apart: height, then width at +4, the output width at -8 and the
    active width at -6), which on the Z 7II holds {2072, 8288, 918, 2760} (Z 6II {1516, 6064,
    1342, 2020}); the Z 7II's entries 1 and 5 are a 1816 x 1212 window at column 472. The
    Z 6II's synthetic records match that table's height and take the still record's width
    over 3 (6104 / 3 = 2034), so records 20 and 21 are now (2781, 2) and (2781, 918): 8344 / 3
    and the table's 918 lines. At run time the Z 7II then sends 2781 and 918 to 0x20061234 and
    0x2006123c and its query returns 918; the panel at 35 s (md5 5d7969bc...) and the
    14,549,305-byte JPEG are the same as with zero records, as the models do not read those
    sensor interface registers. The Z 7II release (25.03 s) reads records 10
    and 11, which are zero (the Z 6II release reads none); records 0..7 are not read in these
    runs.
20. **Program headers per body.** The headers in `programs/z6ii/` give the Z 7II values when a
    program is built with `-DZ6II_BODY_Z7II` (`Z6II_BODY(z6ii, z7ii)` in `z6ii.h`); without it they
    are the Z 6II values as before (a test file using every call compiles to the same code with
    the old and the new headers). Changed for the Z 7II: the task control block table pointer and
    count (0xb18ad81c, 0xb18ad820), the file calls (open 0x105be9ab, read 0x105bea29, close
    0x105be9dd), the status words (0xb25eaeac), the audio stream record (0xb1cf7468), the codec
    calls (write 0x1036eb6f, script 0x1036ee67), the audio start call (0x102debab) and the
    114 task values of `z6ii_task_groups.h`. Kept: the T-Kernel calls and the suspend and resume
    function codes (0x80180100, 0x80190100; the kernel code 0x10108000..0x10130000 differs only in
    data addresses), the call 0x10201369, the 48 MHz counter and the display engine registers.
    The task values come from the task control blocks at 22 s: both bodies have 275 tasks, and
    each task id has the same entry code, stack size and priority on both, so each Z 6II value
    maps to the exinf of the task with the same id (all 114 found; the three groups that moved
    by one shift, +0x78 after -0x10000000 and +0 twice, come out the same). At 22 s both bodies
    hold 0x20200 in status word 0 (main switch bit
    0x200), the display engine's plane registers hold the same size (1024 x 682) and pitches
    (0x800, 0x400), and the audio stream record holds the same words apart from code and data
    addresses (Z 7II 0x102decbb for the Z 6II's 0x102e176f). The DOOM port is still Z 6II only:
    `doom_z6ii.h` stops a Z 7II build and `doom.sh` refuses `MODEL=z7ii`, as its memory
    (0x9044ff00..0x91800000, the load address 0xd04c0000) is Z 7II DRAM in use. No program has
    been run on the Z 7II yet: free memory for one is not known.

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
| readout records, stride 0x50, width +0x12, height +0x1a | +0xfa0 | records 0..7: 8344 x 2 and 8344 x 5672 in turn, as the Z 6II's full-frame pairs; live view's records 20 and 21: 2781 x 2 and 2781 x 918 (milestone 19); the release's 10 and 11 and record 26 zero |
| timing, mode << 6 + rate << 4: line length +2/+4, lines +6, width +8, offset +0xc | +0xbe0c0 | 15 modes x 4 rates; modes 0..3 911 counts, 4..14 470 counts, 5902 lines (5672 + the Z 6II's 230 lines of blanking), 8344 pixels, offset 532 / 374 counts |
| gain codes, 4 bytes a step (two codes) | +0xbe480; mode 3 reads one entry at +0xbe4ac, not indexed by step | steps 0..8 = ISO 64, 100, 200 .. 12800 (step table 0x12062b0c: 13, 15, 18 .. 36 thirds of an EV over ISO 3.125); G = ISO / 64, code = 4095 (1 - 1/G) up to 3966 |
| channel trims, Q12, 8 bytes a step | +0xbe650; mode 3's one entry at +0xbe698 | 1.0, or the gain a capped code leaves out |
| gain mode bytes (milestone 18) | +0xbe4e0, +0xbe500, +0xbe520 | zero: picked by ISO (from 400 on) and gain code buckets for registers 0x0056, 0x041f, 0x059c, 0x05e5, 0x0880, 0x0881, 0x0885; the values are not in the firmware |
| mode command sets, 0x220 bytes each, one per mode (frame op 2) | +0xbf3b0, lengths +0xc13b0 | `81 00 01 d`: register 0x0001 = d, d = 0 or 1 for the still modes 0..3, 5 for live view (mode 8); lengths (4, 0) |

The still modes are 0..3: frame ops 10 and 11 of the op/mode table 0x12062b30 pick set 0 or 1
for them, as ops 8 and 9 of the Z 6II's table (0x120734a0) do for its modes 0..5. At run time
live view uses mode 8 (from 10.1 s; the Z 6II's 11), the release mode 1 (the Z 6II's 5). Register
0x0001 is the model's still marker, as on the Z 6II; what the Z 7II sensor has at 0x0001 is not
known. The command sets of 0x102fe574 (+0xcadd0, lengths +0xcd9a0; used when the request's byte
+0x21 is 2) and the other op tables (+0xbf180, +0xbf280, +0xc18b0..) stay zero: nothing is sent
from them.

## Open differences

- **Ex MCU command 9.** What request 0x0109 with payload[0] = 2 asks the Ex MCU to do, and what
  the pushed command 9 blocks with payload[0] = 6 and 1 stand for, is not known; the answer is
  the block the master's wait accepts (milestone 16).
- **JPEG codec past its destination.** What the codec does when a stream reaches the size in
  0x458 (stop and report that size, raise an error, or keep counting) is not known; the slave's
  interrupt handler (0x10095ade) reads the length at 0x020 when 0x02c bit 31 is set and resets
  the codec on the error bits of 0x480 under 0x484 (bits 18, 22, 23). The model stops at the
  size and reports it, which the size-priority loop takes as too large (milestone 17). The
  emulated picture encodes to about twice the bytes of the camera's own preview of the scene,
  so the first Normal pass on the Z 7II always runs past its destination.
- **Sensor model.** The exposure comes from SHR and the four gain codes; the gain mode bytes
  (registers 0x059c, 0x041f, 0x05e5, 0x0880, 0x0881, 0x0885, 0x0056) are sent as zero and not
  read. How the firmware picks them is known (milestone 18: a switch at ISO 400, gain code
  buckets, readout mode); their values, the meaning of their bits and the Z 7II's conversion
  gain factor are not, as they come from the camera's blob. The still marker is register 0x0001
  of the synthetic mode command sets.
- **Readout records.** Records 20 and 21 (live view) hold sizes from the front end table and
  the Z 6II's pattern (milestone 19); what the sensor interface does with 0x20061234.. is not
  modelled, and the other record fields (+0..+0xe, +0x1c on) are zero on both bodies. The
  Z 7II release reads records 10 and 11 and both bodies read record 26 at 10.28 s; on the
  Z 7II these are zero, and the release's readout size is not known from the images.
- **Parameter banks.** Region places are the Z 7II's; regions 0x13, 0x15 and 0x1c are read at
  the same offsets on both bodies (run-time watch to 25 s); regions 0x23 and 0x24 differ in a
  few fields.
- **Writes into 0x40010000..0x4013a2dc** without the slave (milestone 3): not explained.
- **`programs/`.** The headers take the body at build time (milestone 20), but no program has
  run on the Z 7II: the DOOM port's memory and the Z 6II payload area 0xd0000000 are Z 7II DRAM
  in use, and no free area for a program is known yet (the power-on payload uses the top 0x400
  bytes of the boot block, VA 0x1001fc00, which the MMU maps read-only).
- **The `z6ii` machine is unchanged.** With `Z6_2_0170.bin`, the slave, no card and no settings
  dump, `MODEL=z6ii run_emulator.sh none` reaches live view at 22 s, and the panel and the run
  log are identical to a build of the machine before the body table and the per-body memory
  windows. With the per-body sensor map, LLI windows and blob: with a FAT32 card,
  `Z6II_KEYS="shift@24/3,s@25/1"`, `HANDOVER=25`, the settings dump and the Z 7II sample NEF as
  the scene, the flash image (md5 96f5e9eb...) and the final panel (md5 f575fa38...) are the
  same as before, and the card gets the same 8,220,246-byte `DSC_0001.JPG`.
  With `QUALITY` unset this still holds after the image quality option (same md5s and file),
  and after the Ex MCU's answer to request 0x0109 (milestone 16): same flash image and panel
  md5s and an 8,220,246-byte `DSC_0001.JPG`; the Z 7II still writes the 15,088,900-byte JPEG
  and, with `QUALITY=raw`, the 54,930,034-byte NEF (8288 x 5520, black 1008, white 16383,
  0xc7d5 present).
  The codec's tables in row order (milestone 17) change every JPEG, the Z 6II's included: the
  reference values are now flash image 96f5e9eb..., panel f575fa38... (both unchanged) and a
  7,882,121-byte `DSC_0001.JPG` on the Z 6II; with `QUALITY=raw` a 28,435,119-byte NEF (the
  JpgFromRaw preview changed; raw data unchanged, 6064 x 4040, black 1008, white 16383,
  0xc7d5 present). The Z 7II writes a 14,549,305-byte JPEG and, with `QUALITY=raw`, a
  54,884,978-byte NEF (8288 x 5520, black 1008, white 16383, 0xc7d5 present, raw data the
  sample's times 1.2578 within 0.52).
  The per-body program headers (milestone 20) change no machine source; a clean build after them
  gives the same values (Z 6II flash image, panel and 7,882,121-byte JPEG; Z 7II 14,549,305-byte
  JPEG and 54,884,978-byte NEF).
