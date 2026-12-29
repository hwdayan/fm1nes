/* SPDX-License-Identifier: MPL-2.0 */
/* Minimal freestanding stdio.h shim for PeakRacing/nes (NES_USE_FS=0, NES_LOG_LEVEL=0). */
#pragma once
#include <stddef.h>
#include <stdint.h>
#ifndef NULL
#define NULL ((void *)0)
#endif
