/*
 * The image sensor
 *
 * No QEMU in here
 *
 * Copyright (c) 2026 Arne Baeyens
 *
 * This work is licensed under the terms of the GNU GPL, version 2 or later.
 * See the COPYING file in the top-level directory.
 * SPDX-License-Identifier: GPL-2.0-or-later
 */
#include "sensor_model.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int sensor_scene_load(SensorScene *sc, const char *path)
{
    FILE *f = fopen(path, "rb");
    char magic[8];
    uint32_t wh[2];
    memset(sc, 0, sizeof(*sc));
    if (!f) {
        return -1;
    }
    if (fread(magic, 1, 8, f) != 8 || memcmp(magic, SENSOR_SCENE_MAGIC, 8) || fread(wh, 4, 2, f) != 2 || !wh[0] ||
        !wh[1] || wh[0] > SENSOR_MAX_DIM || wh[1] > SENSOR_MAX_DIM || (wh[0] | wh[1]) & 1) {
        fclose(f);
        return -1;
    }
    const size_t n = (size_t)wh[0] * wh[1];
    uint16_t *px = malloc(n * sizeof(uint16_t));
    if (!px || fread(px, sizeof(uint16_t), n, f) != n) {
        free(px);
        fclose(f);
        return -1;
    }
    fclose(f);
    sc->w = wh[0];
    sc->h = wh[1];
    sc->px = px;
    return 0;
}

static inline uint32_t clampu(int64_t v, uint32_t hi)
{
    return v < 0 ? 0 : v > hi ? hi : (uint32_t)v;
}

void sensor_readout(const SensorScene *sc, uint32_t in_w, uint32_t in_h, uint32_t y0w, uint32_t rows,
                    float exposure, float *out)
{
    const uint32_t fx = sc->w / in_w ? sc->w / in_w : 1, fy = sc->h / in_h ? sc->h / in_h : 1;
    const int64_t x0 = ((int64_t)sc->w - (int64_t)in_w * fx) / 2 & ~1LL;
    const int64_t y0 = ((int64_t)sc->h - (int64_t)in_h * fy) / 2 & ~1LL;
    const float black = SENSOR_BLACK14, n = (float)(fx * fy);
    for (uint32_t yo = 0; yo < rows; yo++) {
        const uint32_t y = y0w + yo;
        const int64_t by = y0 + (int64_t)(y >> 1) * 2 * fy + (y & 1);
        for (uint32_t x = 0; x < in_w; x++) {
            const int64_t bx = x0 + (int64_t)(x >> 1) * 2 * fx + (x & 1);
            float sum = 0;
            for (uint32_t k = 0; k < fy; k++) { /* the f x f pixels of this color in the 2f x 2f block */
                const uint16_t *row = sc->px + (size_t)clampu(by + 2 * k, sc->h - 1) * sc->w;
                for (uint32_t l = 0; l < fx; l++) {
                    sum += row[clampu(bx + 2 * l, sc->w - 1)];
                }
            }
            float v = black + (sum / n - black) * exposure;
            out[(size_t)yo * in_w + x] = v < 0 ? 0 : v > SENSOR_WHITE14 ? SENSOR_WHITE14 : v;
        }
    }
}

/*
 * The Z 6II's IMX410: drive mode 0x0001 (from the mode command sets), SHR 0x0005/0x0006, the gain
 * codes 0x003d, 0x003f, 0x0047, 0x0049, conversion gain 0x05e1.
 */
const SensorRegMap sensor_map_imx410 = {
    .still_reg = 0x0001,
    .shr_reg = 0x0005,
    .gain_regs = { 0x3d, 0x3f, 0x47, 0x49 },
    .hcg_reg = 0x05e1,
    .g_iso100 = SENSOR_G_ISO100,
    .hcg = SENSOR_HCG,
    .dirty = { { 0x0005, 0x0006 }, { 0x003d, 0x004a }, { 0x05e1, 0x05e1 } },
};

/*
 * The Z 7II's sensor, as its frame builder (0x102fe1ea) writes it: 0x0003/0x0004, then SHR at
 * 0x0007/0x0008; the gain codes at 0x001d..0x0020 and 0x0893..0x0896 (block +0xb4, +0xb6, +0xb8,
 * +0xba). Register 0x0001 is the drive mode the synthetic mode command sets write, as on the
 * Z 6II. No register stands for the conversion gain: the block field the Z 6II sends to 0x05e1
 * (+0xbc) goes to 0x059c. The gain mode fill (0x103059ac..) switches at ISO 400 (the Z 6II's at
 * ISO 800, where 0x05e1 becomes 3), but the bytes it sends come from the blob, which the
 * synthetic one leaves zero, and the conversion gain factor is not known. ISO 64 is unity gain
 * (the step table 0x12062b0c starts at ISO 64).
 */
const SensorRegMap sensor_map_z7ii = {
    .still_reg = 0x0001,
    .shr_reg = 0x0007,
    .gain_regs = { 0x1d, 0x1f, 0x893, 0x895 },
    .hcg_reg = 0,
    .g_iso100 = 100.0 / 64.0,
    .hcg = 1.0,
    .dirty = { { 0x0007, 0x0008 }, { 0x001d, 0x0020 }, { 0x0893, 0x0896 } },
};

int sensor_exposure(const SensorRegMap *map, const uint8_t *reg, uint32_t v, uint32_t h, uint32_t ofs_ns,
                    SensorExposure *out)
{
    const unsigned shr = (reg[map->shr_reg] | reg[map->shr_reg + 1] << 8) & 0x3fff;
    double g = 0;
    int n = 0;
    for (int k = 0; k < 4; k++) {
        const unsigned code = (reg[map->gain_regs[k]] | reg[map->gain_regs[k] + 1] << 8) & 0xfff;
        if (code < 4095) {
            g += 4095.0 / (4095 - code);
            n++;
        }
    }
    if (!shr || !n || !v || !h || v < 2 * shr) {
        return -1;
    }
    out->shr = shr;
    out->t_s = (double)(v - 2 * shr) * h / 72e6 + ofs_ns * 1e-9;
    out->gain = g / n;
    out->hcg = map->hcg_reg && reg[map->hcg_reg] == 3;
    out->sens = out->t_s * out->gain * (out->hcg ? map->hcg : 1.0) / map->g_iso100;
    return 0;
}
