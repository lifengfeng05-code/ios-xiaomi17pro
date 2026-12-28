#include <assert.h>
#include <string.h>
#include "peach_board.h"

int
main(void)
{
    assert(peach_board_mode_valid(0));
    assert(peach_board_mode_valid(1));
    assert(peach_board_mode_valid(2));
    assert(!peach_board_mode_valid(-1));
    assert(!peach_board_mode_valid(3));
    assert(strcmp(peach_board_file(0), "bd_p2.elf") == 0);
    assert(strcmp(peach_board_file(1), "bdwlan.elf") == 0);
    assert(strcmp(peach_board_file(2), "bd_q200.elf") == 0);
    assert(strcmp(peach_board_file(99), "bd_p2.elf") == 0);
    return 0;
}
