# Z 7II (firmware C 1.70): addresses for a `z7ii` machine

The Z 7II update `Z7_2_0170.bin` unpacks with `scripts/unpack_fw_update.py --model z7ii` into
`eg1840_mas_01700` (0x2477b7a bytes) and `eg1840_sla_01700` (0x86cd42 bytes). This page lists the
Z 6II firmware addresses the emulator uses and their Z 7II equivalents, with how each was found.
Every Z 7II value was derived from the Z 7II images: from the scatter-load table, static tables
in the initialised data, literal pools and disassembly. Checked afterwards against the Z 6II 1.70
images: the idle loop, the eight T-Kernel stubs (and their function codes), the device-state
machine and its wrappers and the task-table code are byte-identical at the same addresses, and
the wrappers' and the kernel's literals hold the Z 6II and Z 7II values listed below.

Status: **same** = identical code at the same address; **found** = located by structure or
cross-reference; **likely** = consistent evidence, to be confirmed on a running emulator;
**open** = not derived yet.

## Layout

Both images load at 0x10020000 and start with a branch to the ARM scatter-loader, whose region
table sits at image offset 0x14000 (0x14 entries in the master, 0xf in the slave).

| | Z 6II master | Z 7II master | Z 7II slave |
|---|---|---|---|
| initialised data | 0xc1800000 (file 0x2381c14) | 0xb1800000 (file 0x2379f94), 0xaedb8 bytes | 0xc1000000 (file 0x83c4d4) |
| lowest RAM region | at or above 0x80100000 | 0x40000000 (0x10000), then 0x50300000 | 0x80000000 |
| highest RAM region end | | 0xffee5400 | 0xffe66800 |

The master's data moved from 0xc18... to 0xb18..., but not by a fixed offset: objects in it
moved by -0x38 to +0xf0 against a straight -0x10000000, and the persistent settings by +0x13f00.

Consequences for the machine model (`-M z7ii`, see [The Z 7II machine](z7ii.md)):

- the master's DRAM starts at 0x50000000: the boot code writes 0x50000000..0x502fffff before
  the scatter-load, and the regions run up to 0xffee5400. The firmware's MMU table (TTBR0 =
  0xb2b74000 at 10 s) maps 0x40100000..0xffffffff as normal memory, identity, and
  0x40000000..0x400fffff as device memory, execute-never;
- the LLI window stays at 0x40000000 with the slave's 0xc0000000 behind it: without a slave the
  master reads 0x460f0000 and 0x460fff00, exactly the slave's own 0xc60f0000 (0xc618 bytes)
  and 0xc60fff00 (8 bytes) regions, and writes 0x40010000..0x4013a2dc after the power-on
  (no such writes on the Z 6II, whose master alone reads only 0x470f0000 and 0x470fff00, its
  slave's 0xc70f0000 and 0xc70fff00).
  The machine maps a 64 KiB DRAM block at 0x40000000 under the window for the master's
  0x40000000 scatter region;
- the MMU also maps VA 0x10000000..0x108fffff (read-only, executable) to a DRAM copy of the
  flash at 0xbaa00000, VA 0x14000000..0x18afffff to 0xb5f00000.. and VA 0x30000000..0x3dffffff
  to 0x50300000.., 0x5f900000.. and 0xbd200000.. (aliases with other attributes);
- the payload area `CODE = 0xd0000000` of `drive_poweron.py` is DRAM the firmware uses, and so
  are the gaps between its scatter regions (0xaff6dc00..0xb1800000 and 0xb7cfc618..0xbaa00000
  are written by 10 s). The Z 7II payload goes to VA 0x1001fc00 instead, the last 0x400 bytes of
  the boot block: the firmware's copy of it holds only the 8-byte stub `make_flash_image.py`
  writes, zeros after it, and the boot block is not used after the jump to 0x10020000;
- the DOOM demo's addresses (0x9044ff00..0x91800000, 0xd04c0000) are Z 7II DRAM in use and are
  not ported.

## Addresses

| use | Z 6II | Z 7II | status | how |
|---|---|---|---|---|
| `param_flash.py` `CRT_FILE`, `CRT_VA` | 0x2381c14, 0xc1800000 | 0x2379f94, 0xb1800000 | found | scatter table entry 0 |
| `param_flash.py` `HOLDERS_VA` | 0xc185e5fc | 0xb185e5c4 | found | 33 records of 0x2c, record 2 = the image (0x10020000, 0x2940000) |
| `param_flash.py` `DESCS_VA`, count | 0xc185eba8, 0x51 | 0xb185eb70, 0x51 | found | ids 0..0x50 in order after the holders |
| `param_flash.py` `FIRMWARE_HI` | 0x12960000 | 0x12960000 | found | holder 3 base |
| `settings_region.py` `RECORDS_VA`, count | 0xc1873968, 0x5e | 0xb1873a58, 0x5e | found | 0x5e records tiling the image; a {count, count, table} descriptor points at it |
| `settings_region.py` `IMAGE_VA`, size, version | 0xc25614e4, 0x18d94, 0x14 | 0xb25753e4, 0x18d80, 0x14 | found | the records; the default image's header |
| `settings_region.py` `PAGES_VA` | 0x11917284 | 0x11906924 | found | 0x52 pages of 0x1c with cumulative cell counts; literal next to the descriptor table's |
| `settings_region.py` `DESCS_VA` | 0x1190b944 | 0x118fb024 | found | 0xb90 cells of 0x10, ending where the page table starts |
| settings store dump window | 0xc253d000, 0x6c000 | 0xb2551000, 0x84000 | found | covers every InfoData cell (0xb25516f4..0xb25d4324); at 20 s the image header at 0xb25753e4 reads {0x18d80, 0x14} |
| `expeed6.c` `RTOS_MEM_LO` | 0xc1800000 | 0xb1800000 | found | data start |
| `expeed6.c` `RTOS_MEM_HI` | 0xc6100000 | 0xb5f00000 | found | start of scatter entry 3 in both images; the boot code's pair at 0x10020384 is {0xc2be0000, 0xc6100000} on the Z 6II and {0xb2c00000, 0xb5f00000} on the Z 7II; at 22 s all 271 non-zero exinf values of the 275 tasks lie in 0xb1800000..0xb5f00000 |
| `z6ii.h` master DRAM | 0x80100000, 0x7ff00000 | 0x50000000, 0xb0000000 (+ 0x40000000, 0x10000) | found | boot writes, scatter table, MMU table |
| `expeed6_lli.c` master window | slave 0xc0000000 at 0x40000000 | same | found | master reads of the slave's 0xc60f0000/0xc60fff00 regions at 0x460f0000/0x460fff00 |
| `drive_poweron.py` `CODE` | 0xd0000000 | 0x1001fc00 | found | the boot block's tail; executable in the MMU table, zero in the emulated flash |
| `drive_poweron.py` `IDLE`, `IDLE_REENTER` | 0x10107074, 0x10107060 | same | same | idle loop disassembled; the master check words match, the slave's differ |
| `idle-wfi.patch` | 0x10107090 | same | same | |
| `spin-yield.patch` | 0x10120804 | same | same | |
| `drive_poweron.py` `DEVICE_STATE_MACHINE` | 0x10204bda | 0x10204bda | found | a method of the object below |
| `drive_poweron.py` `DEVICE_STATE_OBJ` | 0xc1818be0 | 0xb1818bd0 | found | literal in its wrappers; the method table and the callback at +0xbc match |
| T-Kernel calls in `programs/z6ii/z6ii.h` | 0x101044a4..0x101049f0 | same | same | each stub's function code checked |
| `Z6II_KNL_TCB_TABLE`, `MAX_TSKID`, stride | 0xc18ad81c, 0xc18ad820, 0xd8 | 0xb18ad81c, 0xb18ad820, 0xd8 | found | kernel code loads both and indexes by 0xd8; at run time 0xb2c33008 and 0x200, id 0x01000000+n at +0x08, state in byte +0x2b, name at +0xcc |
| `FW_SENSOR_PARAMS_VA` | 0xc18a7694 | 0xb18a769c | found | literal in 7 places of the Z 7II sensor driver; at 21 s it holds the Z 6II block's leading fields (0x0200000b, 0xc0, .., 0x6689 at +0x30, 0x23c at +0x60, 0x1cd7 at +0x68); the timing fields +0x94..+0xd0 the model reads stay 0 |
| `mipu_model.h` stream page | 0x80000000..0x800fffff | 0x40000000..0x400fffff | found | the MIPU's stream registers +0x488..+0x4a4 hold 0x40000000/0x40008000 (Z 6II 0x80000000/0x80008000); the MMU maps that MiB as device memory |
| `iip_model.c`, `expeed6_mipu.c` DRAM floor | 0x80000000 | 0x50000000 | found | master DRAM start above |
| `RING_MAS` | 0xc7ef0000 | 0xb7cf0000 | found | scatter entry 14, the 0xc618-byte zero-filled block, in both images; the scatter table copy at 0x100340e4 names it in each |
| `Z6II_STATUS` | 0xc25d6fc0 | 0xb25eaeac | found | the only two loads of the literal (Z 6II 0x10436608/0x1043660e) match Z 7II 0x10433ec4/0x10433eca, 16 of 16 instructions around each; at 21 s both bodies hold the same words there (main switch bit 0x200 set) |
| `Z6II_AUDIO_STREAM0` | 0xc1cf7468 | 0xb1cf7468 | found | all 13 loads of the literal in the audio driver (Z 6II 0x102e1776..0x102e1b0a) match Z 7II 0x102decc2..0x102df056 instruction for instruction, each loading 0xb1cf7468 |
| file open, read, close | 0x105c1717, 0x105c1795, 0x105c1749 | 0x105be9ab, 0x105bea29, 0x105be9dd | found | first 60 instructions identical apart from branch targets and literal offsets |
| codec write, codec script | 0x10370cbf, 0x10370fb7 | 0x1036eb6f, 0x1036ee67 | found | same, 60 of 60 |
| audio call (start) | 0x102e1645 | 0x102debab | likely | the first 27 instructions match (register allocation differs), then the stack setup is reordered |
| audio call | 0x10201369 | 0x10201369 | found | 59 of 60 instructions identical |
| task groups (`z6ii_task_groups.h`) | 114 values | 77 by code context | likely | see below |

Task groups: the Z 6II values were grouped by address and each group shifted to match the Z 7II
literal pool. Three groups match completely with one best shift: 0xc1864918..0xc186512c
(32 values, +0x78 after -0x10000000), 0xc1d50288..0xc1d53284 (15, +0) and
0xc1d19e10..0xc1d1b1bc (3, +0). Matching the code around each load of a value (10 instructions
before and 6 after, at most one differing) gives a Z 7II value for 77 of the 114, 69 of them
with a single candidate. The rest have to be read from the task control blocks at run time
(table pointer at 0xb18ad81c).

Method for the function and data rows: a Z 6II function's first instructions, with branch
targets and PC-relative offsets masked, searched within 2 MiB of the same address in the Z 7II
image; a data address from the instructions around each of its loads, searched the same way,
reading the Z 7II literal the matching load uses.

## Parameter flash

The bank layout matches the Z 6II's from 0x12960000 up. The regions `synth_param_banks.py` fills
keep their ids on the Z 7II: 0x13 (0x100 bytes at 0xa100 in container 0x11), 0x15 (0x200 at
0xa400), 0x1c (0x100 at 0xb700), 0x23 (0xd00 at 0x10800), 0x24 (0x2d00 at 0x11500) and 0x50
(0x16e000, bank 0x13e80000). At run time (watch on container 0x11 to 25 s, with a half-press
and a shutter press) both bodies read the same offsets of regions 0x13 (22), 0x15 (34) and 0x1c
(1); in region 0x23 the Z 6II reads +0x89c and the Z 7II +0x850 and +0x894, and in region 0x24
the Z 6II reads +0x68, +0x74, +0x78, +0xd0, +0xd4, +0x120, +0x350 and +0x39c, the Z 7II +0x4b8.

### Sensor blob (region 0x50)

The firmware restores the blob to DRAM (0xc7f00000 on the Z 6II, 0xb7d00000 on the Z 7II, from
the runtime descriptor table), and the sensor driver indexes it from there. Offsets from the
code that reads each table, Z 6II against Z 7II:

| table | Z 6II | Z 7II | code (Z 6II, Z 7II) | ported |
|---|---|---|---|---|
| version, `(b0 << 4 \| b1 >> 4)` | +0xce014 (accepts 0x150..0x15f) | +0xbe014 (accepts 0x150..0x15f) | 0x10302048, 0x10305dac | yes, 0x15 |
| black levels: mode * 33 * 12 + index * 12, level at +6 | +0xc8e00 | +0xaf440 | 0x102fe43c, 0x10301b56 | yes, `SENSOR_BLACK` |
| timing: mode << 6 + rate << 4, field +2 | +0xce180 | +0xbe0c0 | 0x10301e84, 0x10305bf4 | no |
| gain codes | +0xce540, stride 0x10 | +0xbe480, stride 4 | 0x103016c2, 0x103053ac | no |
| second gain table | +0xce5e0 | +0xbe4ac | same functions | no |
| channel trims, stride 8 | +0xce830 | +0xbe650 | same functions | no |
| two halfwords after the trims | +0xce888, +0xce88a | +0xbe6a8, +0xbe6aa | same functions | no |
| readout modes, stride 0x50 | +0xea0 | +0xfa0 | 0x10302348, 0x1030604a | no |

In the readout mode records the fields from +4 on are 2 bytes later on the Z 7II (width at
+0x12, height at +0x1a). The gain code to gain conversion is the same on both. The mode
command sets the Z 6II sends from the blob (0x10302588) come on the Z 7II from literal tables
in the code (0x102fe510.., 0x102fe9c4..0x102fe9d0) through 0x1030621e.

The version check is what raised "Error. Turn camera off and then on again.": with the Z 6II
blob the Z 7II read version 0 there.
