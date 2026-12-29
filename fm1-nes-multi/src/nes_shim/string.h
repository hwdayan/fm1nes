/* SPDX-License-Identifier: MPL-2.0 */
/* Minimal freestanding string.h shim backed by felucca-bsp/chip/libc.c. */
#pragma once
#include <stddef.h>
void *memset(void *d, int c, unsigned n);
void *memcpy(void *d, const void *s, unsigned n);
int memcmp(const void *a, const void *b, unsigned n);
