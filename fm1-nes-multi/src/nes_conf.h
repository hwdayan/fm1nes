/* SPDX-License-Identifier: MPL-2.0 */
/* PeakRacing/nes configuration for bare-metal M-VAVE FM-1 (ST7789 RGB565 + 44.1 kHz audio). */
#pragma once

#define NES_ENABLE_SOUND           1
#define NES_USE_FS                 0
#define NES_FRAME_SKIP             0
#define NES_RAM_LACK               1   /* 256x120 half-screen RGB565 buffer = 60 KiB */
#define NES_COLOR_DEPTH            16
#define NES_COLOR_SWAP             1   /* big-endian RGB565 ready for ST7789 SPI DMA */
#define NES_LOG_LEVEL              0   /* NES_LOG_LEVEL_NONE */
#define NES_ENABLE_HEAVY_MAPPERS   0
#define NES_ENABLE_PLANE1_MAPPERS  0
#define NES_ENABLE_PLANE2_MAPPERS  0
