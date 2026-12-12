# Copyright (c) 2026 Arne Baeyens
# This work is licensed under the terms of the GNU GPL, version 2 or later.
# See the COPYING file in the top-level directory.
# SPDX-License-Identifier: GPL-2.0-or-later
"""The synthetic parameter flash: the regions a boot needs, with no camera's data in them.

Every Nikon Z 6II carries per-body and per-model data (factory tuning, calibration, the sensor's
parameter blob) in the flash above the firmware image, and the update file has none of it.
Some of it is needed to boot and to run live view and a release; this declares exactly those
fields, each in its own unit, and leaves everything else zero:

  - the overheat limits of the temperature channels and of the battery pack: with zeros the
    firmware reports an overheated camera at boot;
  - the accelerometer service's tuning, without which its task never starts;
  - the flicker detector's frame count, without which live view never arms;
  - auto exposure's tuning (its metering bias, convergence gains and steps, slew limits and
    thresholds); the network weights it also holds stay zero, which makes it meter the plain
    average of the picture;
  - from the sensor parameter blob its version byte, black levels, exposure-timing, gain and
    register tables, the sensor command that selects the drive mode, and the readout sizes.

Values are the camera's own for a single limit, tuning value, design constant or register value,
and the ideal one for per-body calibration (gain trims 1.0, gain codes from the gain law).
No bulk table, command set, calibration data or network weight is copied.

make_flash_image.py puts the result into the flash image the machine boots from.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from binstruct import U8, U16, U32, Record, Tagged, scaled  # noqa: E402
from param_flash import ParamFlash  # noqa: E402

DEGC16 = scaled(U32, 16)  # 1/16 degC, the I2C temperature sensor's reading
EV = scaled(U32, 192)  # the firmware's 1/192 EV
GAIN = scaled(U32, 192)  # 192 = 1.0
STEP = scaled(U32, 120)  # fraction of the error per frame, in 1/120
Q12 = scaled(U16, 4096)

# --- container 0x11: factory tuning, tagged regions -------------------------------------------

TEMP = Tagged(  # 0x13
    "TEMP",
    1,
    i2c_limit=DEGC16[3] @ 0x24,  # channel 2, levels 0..2: hot at reading >= limit
    # channels 0 and 1, 10-bit readings that fall as it warms: hot at reading <= limit
    thermistor0_limit=U32[3] @ 0x30,
    thermistor1_limit=U32[2] @ 0x3C,
)

ACCEL = Record(  # 0x15; untagged, as the firmware ignores the name check
    poll_ms=U32 @ 0x20,
    mma_spike_thr=U32 @ 0x24,
    mma_spike_limit=U32 @ 0x28,
    mean_n=U32 @ 0x2C,
    hysteresis=U32[4] @ 0x3C,  # degrees, per sector
    mma_regs=U32[25] @ 0x4C,  # one MMA845x register per word
)
MMA_CTRL_REG1, MMA_CTRL_REG2 = 17, 18  # indices into mma_regs

BATTERY = Tagged(  # 0x1c
    "Battery", 7, pack_temp_limit=U8 @ 0xE4, pack_temp_limit_2=U8 @ 0xE8  # degC
)

SZFLK = Tagged("SZFLK", 4, frames=U32 @ 0x848)  # 0x23, frames the flicker detector accumulates

AE = Tagged(  # 0x24; the network's weights from +0x600 stay zero
    "AE",
    9,
    weight_base=GAIN[2] @ 0x3C,  # the radial weight maps' base; their strengths stay 0: flat
    meter_bias=EV @ 0x60,
    cell_floor=U32 @ 0x98,  # raw counts
    slew_limit=EV @ 0x330,
    slew_limit_2=EV @ 0x33C,
    converge_gain=GAIN[15] @ 0x350,
    converge_step=STEP[3] @ 0x38C,
    converge_gain_2=GAIN[4] @ 0x398,
    dark_threshold=U32 @ 0x3B8,  # raw counts per cell
    bright_threshold=U32 @ 0x3C0,
    dark_threshold_2=U32 @ 0x3C4,
    flag_zone_count=U32[2] @ 0x3C8,  # zones of 25 that raise a scene flag
    # whole EV: the upper and lower limit of a still's two exposure values; zero refuses a release
    still_ev_limit=Record(upper=U32 @ 0, lower=U32 @ 4)[2] @ 0x3D0,
)

# --- region 0x50: the sensor parameter blob ----------------------------------------------------

TIMING = Record(  # per readout mode and rate
    0x10,
    line_length=U16[2] @ 2,  # 72 MHz counts
    lines=U16 @ 6,
    width=U16 @ 8,  # pixels
    offset=U16 @ 0xA,  # integration offset, 72 MHz counts
)

SENSOR_BLOB = Record(
    readout_mode=Record(0x50, width=U16 @ 0x10, height=U16 @ 0x18)[30] @ 0xEA0,
    black_level=Record(12, level=U16 @ 6)[265] @ 0xC8E00,
    version=U8 @ 0xCE014,  # the boot checks it
    timing=TIMING[4][15] @ 0xCE180,
    gain_code=Record(0x10, code=U16[2] @ 0)[10] @ 0xCE540,  # per ISO step; G = 4095/(4095-code)
    gain_code_2=Record(0x10, code=U16[2] @ 0)[10] @ 0xCE5F0,
    gain_mode_regs=U8[0x20][3] @ 0xCE6A0,
    channel_trim=Q12[4][10] @ 0xCE830,  # per ISO step
    mode_cmds=U8[0x200][17] @ 0xCF770,  # one sensor command set per readout mode
    mode_cmd_lengths=U16[2] @ 0xD1B70,  # each command's length, 0 ends the list
)

# The Z 7II's blob (0x16e000 bytes) has the same kinds of tables at other offsets, found by
# matching the code that reads each one in the Z 6II and Z 7II 1.70 images (docs/z7ii_addresses.md).
TIMING_Z7II = Record(  # the Z 6II's record with the offset 2 bytes later (read at +0xc)
    0x10,
    line_length=U16[2] @ 2,
    lines=U16 @ 6,
    width=U16 @ 8,
    offset=U16 @ 0xC,
)

SENSOR_BLOB_Z7II = Record(
    # 2 bytes later than the Z 6II's from +4 on; photo live view reads records 20 and 21
    readout_mode=Record(0x50, width=U16 @ 0x12, height=U16 @ 0x1A)[32] @ 0xFA0,
    black_level=Record(12, level=U16 @ 6)[265] @ 0xAF440,
    version=U8 @ 0xBE014,  # the boot wants (version << 4 | next byte >> 4) in 0x150..0x15f
    timing=TIMING_Z7II[4][15] @ 0xBE0C0,  # mode << 6 + rate << 4, 15 modes
    # per ISO step, 4 bytes a step (two codes); mode 3 reads one entry at +0x2c, not indexed by
    # step (0x1030539a, as the Z 6II's 0x103016b0 does at +0xa0)
    gain_code=Record(4, code=U16[2] @ 0)[11] @ 0xBE480,
    gain_code_2=Record(4, code=U16[2] @ 0) @ 0xBE4AC,
    # register bytes the gain mode fill (0x103059ac.., Z 6II 0x10301cbe..) picks by ISO (from
    # ISO 400 on, 0x103067aa; the Z 6II from ISO 800), gain code buckets and readout mode, for
    # registers 0x059c, 0x041f, 0x05e5 (+0xbe4e0..) and 0x0880, 0x0881, 0x0885 (+0xbe500..);
    # +0xbe520 goes to 0x0056. Left zero: the camera's bytes are not in the firmware
    gain_mode_regs=U8[0x20][2] @ 0xBE4E0,
    # per ISO step, 9 steps, then mode 3's one entry at +0x48; the blob's own tables follow
    # (two halfwords at +0xbe6a8, a signed byte table at +0xbe6c0, Z 6II +0xce8a0)
    channel_trim=Q12[4][10] @ 0xBE650,
    mode_cmds=U8[0x220][15] @ 0xBF3B0,  # one sensor command set per readout mode (frame op 2)
    mode_cmd_lengths=U16[2] @ 0xC13B0,
)

SENSOR_BLACK = 1008  # 14-bit; the sensor model's black level
SENSOR_TIMING = [  # (line_length, lines, width, offset) per readout mode 0..13
    (911, 4270, 6104, 532),
    (470, 4270, 6104, 374),
    (470, 3640, 6104, 374),
    (470, 2478, 3976, 374),
    (470, 1418, 6104, 374),
    (330, 1368, 2036, 252),
    (470, 2478, 3976, 374),
    (470, 1610, 6104, 374),
    (330, 196, 2036, 252),
    (330, 196, 2036, 252),
    (470, 4270, 6104, 374),
    (911, 4270, 6104, 532),
    (470, 4270, 6104, 374),
    (470, 912, 6104, 374),
]
READOUT_SIZES = (  # (width, height) per record: a 2-line read before each mode's own
    6 * [(6104, 2), (6104, 4040)]  # full frame
    + [(6104, 2), (6104, 3412), (3976, 2), (3976, 2250)]  # 4K FX, 4K DX
    + [(6104, 2), (6104, 1138), (2034, 2), (2034, 1138)]  # 1080 FX, 1080/120p
    + [(3976, 2), (3976, 2250), (2034, 2), (2034, 1342)]  # 4K DX, photo live view
    + [(6104, 2), (6104, 4040), (2034, 136), (2034, 136)]  # full frame, a 136-line strip
    + [(2034, 2), (2034, 672)]  # a 672-line band
)
# analog gain per ISO step from ISO 100: G = 1.121 x ISO/100, from ISO 800 the high conversion
# gain's 1.761 x ISO/800; code = 4095 (1 - 1/G), capped where the sensor stops
GAIN_LAW = [1.121, 2.242, 4.484, 1.761, 3.522, 7.044, 14.088, 28.176, 56.352]
GAIN_CODE_CAP = 3966
GAIN_MODE_REGS = [  # the sensor's register bytes per gain mode
    bytes.fromhex("0001000100000100010001000100"),
    bytes.fromhex("292a2929000e001d00"),
    bytes.fromhex("292a2929000e001d00"),
]
# the drive mode (sensor register 0x0001) of mode sets 0..16: 0/1 the stills, 5 photo live view
DRIVE_MODE = {0: 0, 1: 1, 2: 0, 3: 1, 4: 0, 5: 1, 11: 5, 12: 1, 15: 1}

# The Z 7II: still readout 8344 x 5672 (active 8288 x 5520), from the firmware's size table at
# 0x119815d8. The timing records are design values, not camera data: the Z 6II's line lengths and
# offsets with the Z 7II's frame, 8344 pixels and the Z 6II's full-frame blanking (230 lines) over
# 5672 rows, for every mode. The driver sets each frame's length itself from them (live view at
# 24.9 s: 470 counts a line, 2556 lines, SHR 641, the 374-count offset as 5190 ns).
STILL_Z7II = (8344, 5672)
SENSOR_TIMING_Z7II = 4 * [(911, 5902, 8344, 532)] + 11 * [(470, 5902, 8344, 374)]
# the stills' 2-line read and frame, as on the Z 6II, in records 0..7. Photo live view reads
# records 20 and 21 (the Z 6II 22 and 23, (2034, 2) and (2034, 1342)): the Z 6II's height is the
# front end's live view input height (2020 x 1342 in the firmware's front end table at
# 0x119c7484), its width the still record's 6104 / 3; the Z 7II's table (0x119b6afc) gives
# 2760 x 918, so 918 lines and 8344 / 3 = 2781 pixels
LIVE_VIEW_Z7II = (8344 // 3, 918)
READOUT_SIZES_Z7II = (
    4 * [(8344, 2), STILL_Z7II]
    + 12 * [(0, 0)]
    + [(LIVE_VIEW_Z7II[0], 2), LIVE_VIEW_Z7II]
)
# per ISO step: the step table 0x12062b0c holds 13, 15, 18 .. 36 thirds of an EV over ISO 3.125,
# that is ISO 64, 100, 200 .. 12800; ISO 64 is unity gain (sensor_model.c), G = ISO / 64
GAIN_LAW_Z7II = [iso / 64 for iso in (64, 100, 200, 400, 800, 1600, 3200, 6400, 12800)]
# the drive mode of the Z 7II's mode sets: 0..3 are the stills (frame ops 10, 11 pick set 0 or 1
# by mode, as ops 8, 9 do for the Z 6II's 0..5), 8 is photo live view (sent at 10.1 s and after
# a release; the Z 6II's 11), 1 the still the release sends (the Z 6II's 5)
DRIVE_MODE_Z7II = {0: 0, 1: 1, 2: 0, 3: 1, 8: 5}


def sensor_write(reg, value):
    """One command of a sensor command set: 0x81, the register's address, a data byte."""
    return bytes((0x81, reg >> 8, reg & 0xFF, value))


def gain_code(gain):
    return min(round(4095 * (1 - 1 / gain)), GAIN_CODE_CAP)


def gain_trim(gain):
    """1.0, or for a capped code the gain it leaves out."""
    code = gain_code(gain)
    return 1.0 if code < GAIN_CODE_CAP else gain * (4095 - code) / 4095


# --- the regions -------------------------------------------------------------------------------


def declared(body="z6ii"):
    """{region id: (its declaration, the values it sets)} for `body` (param_flash.MODELS)."""
    codes = [{"code": (gain_code(g), gain_code(g))} for g in GAIN_LAW]
    regions = {
        0x13: (
            TEMP,
            dict(
                i2c_limit=(68, 68, 67),
                thermistor0_limit=(157, 157, 164),
                thermistor1_limit=(203, 212),
            ),
        ),
        0x15: (
            ACCEL,
            dict(
                poll_ms=50,
                mma_spike_thr=50,
                mma_spike_limit=3,
                mean_n=2,
                hysteresis=4 * [10],
                mma_regs={MMA_CTRL_REG1: 0x2D, MMA_CTRL_REG2: 0x02},  # 12.5 Hz low-noise, high-res
            ),
        ),
        0x1C: (BATTERY, dict(pack_temp_limit=70, pack_temp_limit_2=65)),
        0x23: (SZFLK, dict(frames=60)),
        0x24: (
            AE,
            dict(  # the gains and steps in the firmware's units
                weight_base=(1.0, 1.0),
                meter_bias=54 / 192,
                cell_floor=100,
                slew_limit=20,
                slew_limit_2=2,
                converge_gain=[g / 192 for g in (192, 173, 96, 96, 96, 154, 192, 192)]
                + [g / 192 for g in (192, 192, 192, 192, 29, 29, 192)],
                converge_step=[s / 120 for s in (48, 40, 24)],
                converge_gain_2=[g / 192 for g in (192, 77, 192, 192)],
                dark_threshold=200,
                bright_threshold=15200,
                dark_threshold_2=100,
                flag_zone_count=(20, 20),
                still_ev_limit=[{"upper": 15, "lower": 5}, {"upper": 13, "lower": 6}],
            ),
        ),
        0x50: (
            SENSOR_BLOB,
            dict(
                readout_mode=[{"width": w, "height": h} for w, h in READOUT_SIZES],
                black_level=265 * [{"level": SENSOR_BLACK}],
                version=0x15,
                timing=[
                    4 * [{"line_length": (h, h), "lines": v, "width": w, "offset": o}]
                    for h, v, w, o in SENSOR_TIMING
                ],
                gain_code=codes,
                gain_code_2=codes,
                gain_mode_regs=GAIN_MODE_REGS,
                channel_trim=[4 * [gain_trim(g)] for g in GAIN_LAW] + [4 * [1.0]],
                mode_cmds={i: sensor_write(0x0001, d) for i, d in DRIVE_MODE.items()},
                mode_cmd_lengths=(4, 0),
            ),
        ),
    }
    if body == "z7ii":
        codes7 = [{"code": (gain_code(g), gain_code(g))} for g in GAIN_LAW_Z7II]
        trims7 = [4 * [gain_trim(g)] for g in GAIN_LAW_Z7II]
        regions[0x50] = (
            SENSOR_BLOB_Z7II,
            dict(
                readout_mode=[{"width": w, "height": h} for w, h in READOUT_SIZES_Z7II],
                black_level=265 * [{"level": SENSOR_BLACK}],
                version=0x15,
                timing=[
                    4 * [{"line_length": (h, h), "lines": v, "width": w, "offset": o}]
                    for h, v, w, o in SENSOR_TIMING_Z7II
                ],
                gain_code=codes7,
                gain_code_2=codes7[0],
                channel_trim=trims7 + [4 * [1.0]],
                mode_cmds={i: sensor_write(0x0001, d) for i, d in DRIVE_MODE_Z7II.items()},
                mode_cmd_lengths=(4, 0),
            ),
        )
    return regions


def regions(body="z6ii"):
    """{region id: its bank image}."""
    return {rid: decl(**values) for rid, (decl, values) in declared(body).items()}


def flash(layout):
    """The synthetic flash, as a ParamFlash."""
    out = ParamFlash(layout)
    out.put_regions(regions(layout.model.name))
    return out
