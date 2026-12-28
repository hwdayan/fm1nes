#ifndef FM1_RAM_ROM_H
#define FM1_RAM_ROM_H
#include <stddef.h>
#include <stdint.h>

/* 16-byte iNES 1.0 header + max 32 KiB PRG + max 32 KiB CHR (NROM/CNROM).
 * Lives purely in internal SRAM BSS — ZERO flash writes ever occur. */
#define FM1_RAM_ROM_MAX 65552u

typedef void (*fm1_ram_rom_reply)(void *, const char *);

/* Returns pointer to a validated RAM-loaded iNES ROM and sets *size,
 * or NULL if no RAM ROM is currently loaded (fall back to built-in ROM). */
const uint8_t *fm1_ram_rom_data(size_t *size);

/* Abort any in-progress transfer (preserves an already-loaded valid ROM). */
void fm1_ram_rom_abort_active(void);

/* Check transfer inactivity timeout (10s). */
void fm1_ram_rom_tick(uint32_t now, fm1_ram_rom_reply reply, void *ctx);

/* Handle ROM* commands from CDC protocol. Returns 1 if line was handled, 0 otherwise. */
int fm1_ram_rom_command(const char *line, uint32_t now, fm1_ram_rom_reply reply, void *ctx);

/* Returns 1 if a RAM ROM upload is currently active. */
int fm1_ram_rom_active(void);

#endif
