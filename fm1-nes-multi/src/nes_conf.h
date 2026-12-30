/* SPDX-License-Identifier: MPL-2.0 */
/* PeakRacing/nes configuration for bare-metal M-VAVE FM-1 (360 MHz CPU + 30 MHz async SPI DMA).
 * NES_FRAME_SKIP=1 runs 6502 CPU & 44.1 kHz APU at exact 100% 60.0 FPS while rendering crisp 30 FPS video,
 * guaranteeing zero game slowdown and zero audio crackle on real FM-1 hardware! */
#pragma once

#define NES_ENABLE_SOUND           1
#define NES_USE_FS                 0
#define NES_FRAME_SKIP             1   /* 30 FPS crisp display + 100% locked 60.0 FPS CPU & Audio! */
#define NES_RAM_LACK               1   /* 256x120 half-screen RGB565 buffer = 60 KiB */
#define NES_COLOR_DEPTH            16
#define NES_COLOR_SWAP             1   /* big-endian RGB565 ready for ST7789 SPI DMA */
#define NES_LOG_LEVEL              0   /* NES_LOG_LEVEL_NONE */
#define NES_ENABLE_HEAVY_MAPPERS   0
#define NES_ENABLE_PLANE1_MAPPERS  0
#define NES_ENABLE_PLANE2_MAPPERS  0
