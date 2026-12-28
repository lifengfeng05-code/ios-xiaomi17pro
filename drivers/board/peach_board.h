/* Peach board data names. Mode 0 preserves the Pro Max default. */
#ifndef HAKIOS_PEACH_BOARD_H
#define HAKIOS_PEACH_BOARD_H

static inline int
peach_board_mode_valid(int mode)
{
    return mode >= 0 && mode <= 2;
}

static inline const char *
peach_board_file(unsigned mode)
{
    return mode == 2 ? "bd_q200.elf" : mode == 1 ? "bdwlan.elf" : "bd_p2.elf";
}

#endif
