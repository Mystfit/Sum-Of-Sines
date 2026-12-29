#include "film.h"
extern const u8 song_data[], player_data[], player_end[];
#ifndef BEGIN
#define BEGIN 0                                         // for tests: the second at which the pictures begin, without sound
#endif

static void sound_load(void)
{
    vu8* z = (vu8*) 0xA00000; Z80_requestBus(TRUE);
    for (const u8* p = player_data; p < player_end; p++) *z++ = *p;
    z = (vu8*) 0xA00000; z[0x50] = (u32) song_data >> 15;
    z[0x51] = pal_console ? 65 : 36; z[0x52] = 95; z[0x53] = z[0x54] = 0; z[0x55] = 0xFF;      // the Z80 reads the cartridge from line 26 to line 196
    Z80_startReset(); Z80_releaseBus(); waitSubTick(10); Z80_endReset();
}
static bool sound_ready(void) { Z80_requestBus(TRUE); u8 r = *(vu8*) 0xA00054; Z80_releaseBus(); return r; }
static void sound_go(void) { Z80_requestBus(TRUE); *(vu8*) 0xA00053 = 1; Z80_releaseBus(); }

int main(bool hard)
{
    video_init(); fade = 0;
    #if !BEGIN
    sound_load(); while (!sound_ready()) waitMs(5);
    #endif
    queue(sprite_tiles, V_SPRITE_TILES, SPRITE_N * 32); queue(snow_tiles, V_EXTRA, 19 * 32);
    for (u16 i = 0; i < 4; i++) queue((u8*) snow_tiles + 16 * 32, V_EXTRA + (19 + i) * 32, 32);
    queue_wait();
    #if !BEGIN
    { u16 v = vcount; while (vcount == v) ; waitMs(2); sound_go(); v = vcount; while (vcount == v) ; }        // the Z80 starts with this vertical interrupt
    #endif
    video_start(FR(BEGIN)); (void) hard;
    #ifdef SONG_ONLY
    while (TRUE) frame();             // for tests: what the song sounds like when nothing else happens
    #endif
    film(); while (TRUE) frame();
}
