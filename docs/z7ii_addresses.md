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
  not ported (a Z 7II build of the port stops with an error, and `doom.sh` refuses `MODEL=z7ii`).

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
| `expeed6_lli.c` slave window (`sla_window_peer`) | master 0xc0000000 at 0x40000000 | master 0xb0000000 | found | slave window tables (Z 6II 0x10870bd8, Z 7II 0x1087100c): {0x10000000, 0x40000000, peer, 1}, the next word the ring (0xc7ef0000, 0xb7cf0000); at run time the Z 7II slave reads the card request at 0x47cf0000 (10.2220 s), the Z 6II slave at 0x47ef0000 |
| `expeed6_lli.c` master DMA windows 0..3 (`lli_mas_low_window`) | bus 0, 0x04000000, 0x08000000, 0x10000000 | bus 0, 0x08000000, 0x10000000, 0x18000000 | found | master window tables (Z 6II 0x1244c0c4, Z 7II 0x12444444): first block {0x08000000 / 0x10000000, bus 0, 0x8c000000 / 0xe0000000}, second {0x10000000, bus 0x08000000 / 0x10000000, 0x80000000}; at run time the windows get 0x8c000/0x90000 (Z 6II) and 0xe0000/0xe8000 (Z 7II), 64 and 128 MiB apart; the still's slave half goes to bus 0x0bb15cc0 (Z 6II, window 2) and 0x12d0b080 (Z 7II, window 2) |
| `drive_poweron.py` `CODE` | 0xd0000000 | 0x1001fc00 | found | the boot block's tail; executable in the MMU table, zero in the emulated flash |
| `drive_poweron.py` `IDLE`, `IDLE_REENTER` | 0x10107074, 0x10107060 | same | same | idle loop disassembled; the master check words match, the slave's differ |
| `idle-wfi.patch` | 0x10107090 | same | same | |
| `spin-yield.patch` | 0x10120804 | same | same | |
| `drive_poweron.py` `DEVICE_STATE_MACHINE` | 0x10204bda | 0x10204bda | found | a method of the object below |
| `drive_poweron.py` `DEVICE_STATE_OBJ` | 0xc1818be0 | 0xb1818bd0 | found | literal in its wrappers; the method table and the callback at +0xbc match |
| T-Kernel calls in `programs/z6ii/z6ii.h` | 0x101044a4..0x101049f0 | same | same | each stub's function code checked |
| `tk_sus_tsk`, `tk_rsm_tsk` function codes (`svc 6`, no stub in the images) | 0x80180100, 0x80190100 | same | same | the kernel code 0x10108000..0x10130000 differs only in data address literals (0xc18a.. / 0xb18a.., 0xc2b2.. / 0xb2b4..) |
| `Z6II_KNL_TCB_TABLE`, `MAX_TSKID`, stride | 0xc18ad81c, 0xc18ad820, 0xd8 | 0xb18ad81c, 0xb18ad820, 0xd8 | found | kernel code loads both and indexes by 0xd8; at run time 0xb2c33008 and 0x200, id 0x01000000+n at +0x08, state in byte +0x2b, name at +0xcc |
| `FW_SENSOR_PARAMS_VA` | 0xc18a7694 | 0xb18a769c | found | literal in 7 places of the Z 7II sensor driver; at 21 s it holds the Z 6II block's leading fields (0x0200000b, 0xc0, .., 0x6689 at +0x30, 0x23c at +0x60, 0x1cd7 at +0x68); with the blob's timing and gain tables the fields the model reads are set (24.9 s: +0x94 = 2556, +0x9c = 470, +0xa0 = 5190, +0xac = 641) |
| `mipu_model.h` stream page | 0x80000000..0x800fffff | 0x40000000..0x400fffff | found | the MIPU's stream registers +0x488..+0x4a4 hold 0x40000000/0x40008000 (Z 6II 0x80000000/0x80008000); the MMU maps that MiB as device memory |
| `iip_model.c`, `expeed6_mipu.c` DRAM floor | 0x80000000 | 0x50000000 | found | master DRAM start above |
| `RING_MAS` | 0xc7ef0000 | 0xb7cf0000 | found | scatter entry 14, the 0xc618-byte zero-filled block, in both images; the scatter table copy at 0x100340e4 names it in each |
| `Z6II_STATUS` | 0xc25d6fc0 | 0xb25eaeac | found | the only two loads of the literal (Z 6II 0x10436608/0x1043660e) match Z 7II 0x10433ec4/0x10433eca, 16 of 16 instructions around each; at 21 s and 22 s both bodies hold the same words there (word 0 = 0x20200, main switch bit 0x200 set) |
| `Z6II_AUDIO_STREAM0` | 0xc1cf7468 | 0xb1cf7468 | found | all 13 loads of the literal in the audio driver (Z 6II 0x102e1776..0x102e1b0a) match Z 7II 0x102decc2..0x102df056 instruction for instruction, each loading 0xb1cf7468; at 22 s the record and the audio task's exinf 0x28 bytes before it hold the same words on both bodies apart from code and data addresses |
| file open, read, close | 0x105c1717, 0x105c1795, 0x105c1749 | 0x105be9ab, 0x105bea29, 0x105be9dd | found | first 60 instructions identical apart from branch targets and literal offsets |
| codec write, codec script | 0x10370cbf, 0x10370fb7 | 0x1036eb6f, 0x1036ee67 | found | same, 60 of 60 |
| audio call (start) | 0x102e1645 | 0x102debab | found | the first 27 instructions match (register allocation differs), then the stack setup is reordered; it loads the stream area (0xc1cf74d8 / 0xb1cf74d8) and the local helpers 0x36 and 0x48 bytes before its start in both images |
| audio call | 0x10201369 | 0x10201369 | found | 59 of 60 instructions identical |
| sensor frame builder (per-frame register commands) | 0x102fae98 | 0x102fe1ea | found | same block offsets read for each register (see the register map in [The Z 7II machine](z7ii.md)); r1 = 0xb18a769c at run time (11.6 s) |
| sensor command set sender (blob frames, lengths list ending in 0) | 0x10302588 | 0x1030621e | found | identical loop; called from 0x102fe442, 0x102fe4fa, 0x102fe5e8, 0x102fe6a4 |
| release controller, its "allowed" query | 0x1022c28a, 0x10229c96 | 0x1022c40e, 0x10229e1a | found | same code; coverage after a full press diverges at the query's result |
| release "allowed" flag | 0xc1869788 | 0xb1869878 | found | literal at 0x10229d0c / 0x10229e90 minus 0x28; 1 on both at 24.9 s (0 on the Z 7II before the slave window fix) |
| release blocking set, mask (bit set descriptors) | 0xc18697a8, 0xc18697b0 | 0xb1869898, 0xb18698a0 | found | {124, words}; at 24.9 s the words are {0, 0x000a0000, 0, 0} on both (before the slave window fix the Z 7II also had bits 0x2e and 0x61) |
| condition set/clear | 0x102273c2 | 0x10227542 | found | called with 0x2e from 0x10225efa (Z 6II 0x10225d88) and 0x61 from 0x102264d2 (Z 6II 0x10226362) |
| remaining-shot property record (id 0x105, key 0x2f24) | 0xc1878180 | 0xb1878270 | found | Z 6II value 0x78 (120) from 10.2126 s, Z 7II 0x43 (67) from 11 s (0 before the slave window fix) |
| card slot readiness check | 0x104992f4 | 0x104969d4 | found | identical; the two slot object pointers at 0xc189db04 / 0xb189dae4 |
| slot probe, request to the card task | 0x104969c4, 0x10485792 | 0x104940a4, 0x10482e72 | found | identical; handled (handler 0x10482bfc, Z 6II 0x1048551c) once the slave's LLI window is per body |
| card task: slot request to the slave, reply handler | 0x1048591c, 0x1048551c | 0x10482ffc, 0x10482bfc | found | first 16 instructions identical; request {4, 1} sends module 8, command 3 to the slave; the reply 0x42070001 runs the handler (Z 7II 10.22295 s) |
| inter-engine message send, master router | 0x1038aa6e, 0x1038a9f4 | 0x10388666, 0x103885ec | found | byte +4 of a message is the module (8: the card task); slave router Z 6II 0x10067768, Z 7II 0x10067760 |
| sensor frame op/mode table | 0x120734a0 (17 modes) | 0x12062b30 (15 modes) | found | 22 ops a row; op 2 (mode command set) and op 3 index the set by mode; ops 8, 9 (Z 6II) and 10, 11 (Z 7II) give 0/1 for the still modes |
| gain table fill, gain to block | 0x103016b0, 0x1030177e | 0x1030539a, 0x10305468 | found | same code with the table offsets and stride changed (Z 6II +0xce540 stride 0x10, +0xce830; Z 7II +0xbe480 stride 4, +0xbe650; mode 3 at +0xa0/+0x2c and +0x48) |
| gain mode selector: exposure {x, y}, 1 when y >= n x / 3 | 0x10302ad6, n = 24 (ISO 800) | 0x103067aa, n = 21 (ISO 400) | found | called by the gain mode fill once per gain pair; at run time on the Z 7II x = 192, y = 960 at ISO 100, 1792 at ISO 2000 (milestone 18) |
| gain mode fields to sensor registers (frame op 4) | 0x102faf70: +0xbc/+0xbd 0x05e1/2, +0xbe 0x05a6, +0xbf 0x05a8, +0xc0 0x041f, +0xc1/+0xc2 0x05f7/8, +0xc3 0x0424, +0xc4 0x0055 | 0x102fe2e4: +0xbc 0x059c, +0xbd 0x041f, +0xbe 0x05e5, +0xbf/+0xc1 0x0880/1, +0xc0 0x0885, +0xc2 0x0056 | found | commands `81 hh ll data` with the gain codes at 0x003d/0x0047 (Z 6II), 0x001d/0x0893 (Z 7II) |
| ISO step table (thirds of an EV over ISO 3.125) | 0x1207347c: 15..39 (ISO 100..25600) | 0x12062b0c: 13, 15..36 (ISO 64, 100..12800) | found | read by the gain-to-block functions above (`ldr r1, [r0, r5, lsl #2]`) |
| InfoData getter (key, out), setter (key, value, changed) | 0x101017d8, 0x10101a5a | same | same | same code, the literals point to each image's tables (descriptors Z 6II 0x1190b944, Z 7II 0x118fb024; pages 0x11917284, 0x11906924); descriptor byte +0 the type, +4 size, +8 the cell, +0xc a pointer to the default; key to cell index 0x10101f52 (page table +0xc), banked copy 0x10101f6a (page table +0x14: {count, copy bases, cell pointers}) |
| image quality, JPEG compression (persistent, page 5) | keys 0x0501, 0x0502: 0xc2561cd0, 0xc2561cd4 | same keys: 0xb2575bd0, 0xb2575bd4 | found | type 7, 4 bytes, defaults 3 and 1 in both; page 5 has six copies (Z 7II table 0xb18716d0, copies 0x248 apart from 0xb2575bcc); at run time 0x0501 = 0 writes a NEF and a JPEG on both bodies, 1 a NEF alone on the Z 7II |
| shooting state copies of them (page 0x16, not persistent) | keys 0x161a, 0x1619: 0xc253d8d0, 0xc253d8cc | same keys: 0xb25517d0, 0xb25517cc | found | set at 10.06 s by the batch setter below from 0x0501 and 0x0502; read 38 times each from 24.95 s to 25.74 s (0x0501 and 0x0502: 9 times each) (Z 7II, release at 25 s) |
| rule tables {0x1b0c, persistent key, state key} | 0x118fcd8c (0x0501), 0x118fcd14 (0x0502) | 0x118ec46c, 0x118ec3f4 | found | the same three words in both images |
| batch setter (count +4, keys +8, values +0xc) | 0x1026cdfe | 0x1026bb9e | found | first 20 bytes identical; at 10.0567 s on the Z 7II 186 keys of pages 0x16 and 0x1b, 0x161a at index 0x27 and 0x1619 at 0x64, called from 0x1035791c |
| PTP 0x5004 (image quality) getter | 0x104cc012 | 0x104c94ba | found | same branches on 0x161a, 0x161c, 0x1619 and, for JPEG, 0x0106; codes 7 (NEF), 8/10/12 (NEF + JPEG), 0/2/4 (JPEG; 8/10/12 when 0x0106 = 1) |
| maker note quality string (`FINE`/`NORMAL`/`BASIC` from shot record byte +0x21f or +0x245) | master 0x104fae26, slave 0x1013e192 | master 0x104f82d2, slave 0x1013dd76 | found | the slave's copy runs for the file (Z 7II 28.09 s, record 0xc29b9040, +0x21f = 1 with JPEG Normal); file type 1 `RAW`, 2 `RGB` |
| Ex MCU request 0x0109 and its wait (flag bit 4, 3000 ms) | 0x1039942a, wait 0x10399482, flag 0xc18682ac | 0x10397022, wait 0x1039707a, flag 0xb186832c | found | same code; bit 4 set for event 0x03030001 (Z 6II 0x10396b6a via the Ex MCU event dispatcher 0x10241c8c), raised by a class 2 command 9 block with payload[0] = 3; at run time (Z 6II, no answer) the 11.84 s request waited until the pushed block at 13.60 s |
| work queue of the waiting task (60 items of 0x5c, put, post) | 0xc23d9f14, 0x10225714, 0x1031624c | open | found (Z 6II) | full from 12.85 s while the task waits; a full queue drops the item (0x10225756); live view's item 0x10316370 raises event 0xc for the state machine 0x1031f668 (state byte 0xc1868a71, 6 to 8) |
| slave: JPEG job loop, its step, codec job setup, codec interrupt handler | 0x100b1c42, 0x100b1ad2, 0x10095e60, 0x10095ae6 | 0x100b1c3a, 0x100b1aca, 0x10095e58, 0x10095ade | found | first 16 to 24 bytes identical (Z 6II 8 bytes later); at run time (Z 7II) the setup runs on the slave from 0x100b1d0a for each of the 10 codec jobs of a Normal shot; setup writes 0x458 = job +0x68 >> 9 (0x10096040) |
| slave: JPEG rate controller, table scale, band check, retry scale (types 0 and 5), its table | 0x1012f926, 0x1012f946, 0x1012f6de, 0x1012f986, 0x101ef344 | 0x1012f542, 0x1012f562, 0x1012f2fa, 0x1012f5a2, 0x101ef740 | found | first 20 to 24 bytes and the 50-pair table identical; called through the ops table at run time (r1 = 0x1012f543); the table reproduces the run-time retry scale 0x10a3 to 0x19cc |
| task groups (`z6ii_task_groups.h`) | 114 values | 114 values | found | by task id at run time, see below |
| display engine plane registers (`Z6II_DISPENG` + 0x6204, 0x6440, 0x6500, 0x64c0, 0x6540) | 0x20140000 | same | same | SoC registers; at 22 s both bodies hold size 1024 x 682 and pitches 0x800 / 0x400, the colour and alpha bases in each body's DRAM |

Task groups: the values are the tasks' exinf (TCB +0x0c). The task control block tables at 22 s
(default boot, slave, no card; Z 6II table 0xc2c15008, Z 7II 0xb2c33008, 0x200 entries of 0xd8)
hold 275 live tasks on both bodies, and every task id has the same entry code (first 24
instructions), stack size (+0x20), priority (+0x29) and attributes (+0x10) on both. Each Z 6II
value belongs to one task; the Z 7II value is the exinf of the task with the same id. All 114
are found; they agree with the three groups that match the Z 7II literal pool with one shift:
0xc1864918..0xc186512c (32 values, +0x78 after -0x10000000), 0xc1d50288..0xc1d53284 (15, +0)
and 0xc1d19e10..0xc1d1b1bc (3, +0). Task names (+0xcc) are empty except `InitTask`.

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
| timing: mode << 6 + rate << 4, line length +2, lines +6, width +8, offset +0xa (Z 6II) / +0xc (Z 7II) | +0xce180 | +0xbe0c0 | 0x10301e84, 0x10305bf4 | yes, design values |
| gain codes | +0xce540, stride 0x10 | +0xbe480, stride 4 | 0x103016c2, 0x103053ac | yes, ISO 64..12800 |
| mode 3's gain entry (one, not indexed by step) | +0xce5e0 | +0xbe4ac | same functions | yes, ISO 64 |
| channel trims, stride 8 | +0xce830 (mode 3's entry +0xce878) | +0xbe650 (mode 3's entry +0xbe698) | same functions | yes, 9 steps and mode 3's entry |
| four signed byte adjustments, a pointer the exposure code sets in some cases (else none) | +0xce8a0 | +0xbe6c0 | 0x102fd2a8, 0x10300a96 | no (zero) |
| gain mode bytes | +0xce6a0 (3 x 0x20), +0xce700..703 | +0xbe4e0, +0xbe500 (2 x 0x20), +0xbe520 | 0x10301cbe.., 0x103059ac.. (+0xbe520: 0x1030580e) | declared, zero (Z 7II) |
| two halfwords after the trims | +0xce888, +0xce88a | +0xbe6a8, +0xbe6aa | same functions | no |
| readout modes, stride 0x50 | +0xea0 | +0xfa0 | 0x10302348, 0x1030604a; to the sensor interface 0x102fbbec, 0x102fefc0 | yes, records 0..7, 20, 21 |
| mode command sets (frame op 2), 0x200 / 0x220 bytes a mode, shared lengths list | +0xcf770, +0xd1b70 | +0xbf3b0, +0xc13b0 | 0x102faf18, 0x102fe270 | yes, register 0x0001 |
| command sets sent by 0x102fe574 (32-byte records, lengths list) | not matched | +0xcadd0, +0xcd9a0 | 0x102fe574 (Z 7II) | no |
| other command sets (literal table 0x102fe510..0x102fe570) | | +0xbf180, +0xbf280 (lengths +0xbf2b0), +0xc18b0.. | 0x102fe1ea | no |

In the readout mode records the fields from +4 on are 2 bytes later on the Z 7II (width at
+0x12, height at +0x1a). The gain code to gain conversion is the same on both. The mode
command sets the Z 6II sends from the blob (0x10302588) come on the Z 7II from literal tables
in the code (0x102fe510.., 0x102fe9c4..0x102fe9d0) through 0x1030621e.

Live view reads readout records 20 and 21 on the Z 7II (22 and 23 on the Z 6II, run-time
read watch to 18 s); after a full press the Z 6II reads none of the readout records, the Z 7II
records 10 and 11 (25.03 s); both read record 26 once at 10.28 s. The record index is the
op/mode index of 0x102ff282 (Z 6II 0x102fbd00) through the identity table 0x12062cc9
(Z 6II 0x12073695). 0x102fefc0 (Z 6II 0x102fbbec) sends width and height to the sensor
interface's 0x20061234 and 0x2006123c (writer 0x10295c10); the query 0x10305fc0 (Z 6II
0x103022d0) returns the height at +0x10. The live view sizes come from the front end table:
descriptor {0x119b6afc, 6} at 0x119ba12c (Z 6II {0x119c7484, 5} at 0x119caa20), entries 0x178
bytes apart, entry 0 = the run-time front end input, 2760 x 918 (Z 6II 2020 x 1342).
Op 3 of the Z 7II frame builder sends register 0x0004 as byte 7 of the mode's command set
(blob +0xbf3b7 + mode * 0x220) masked with 0xe0, then SHR to 0x0007/0x0008. At run time the
Z 7II sends mode sets 8 (10.1 s, 12.0 s: live view), 11 (11.8 s) and 1 (the release); the
Z 6II 11, 13 and 5 at the same points. The
firmware's own size tables (Z 6II 0x11991f2c, Z 7II 0x119815d8) pair 6104 x 4222 and 6064 x 4040
on the Z 6II with 8344 x 5672 and 8288 x 5520 on the Z 7II.

The version check is what raised "Error. Turn camera off and then on again.": with the Z 6II
blob the Z 7II read version 0 there.
