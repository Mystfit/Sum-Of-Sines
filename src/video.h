// The picture side of the machine: when to talk to the VDP, and how.
#pragma once
#include <genesis.h>

// The film is 176 lines high, with bars of 24 lines above and below. In the bars the display is off, which gives three times as much time
// for copying to video memory as the vertical blank alone. All copying happens there, never while the picture is drawn,
// because the Z80 reads the song from the cartridge during the picture (see player.s80).
#define TOP       24
#define LINES     176
#define V_PLANE_A 0xC000            // tile 1536
#define V_HSCROLL 0xD000
#define V_SPRITES 0xD400
#define V_SPRITE_TILES 0xD800       // tile 1728, 64 tiles
#define V_PLANE_B 0xE000
#define V_EXTRA   0xF000            // tile 1920, 128 tiles
#define T_SPR     1728
#define T_EXTRA   1920
#define PAL(p)    ((p) << 13)
#define PRIO      0x8000

#define FR(s) ((u16)((s) * 59.9227))    // seconds of the song in frames of an NTSC console

extern vu16 vcount;                 // vertical interrupts since the song began
extern u16 now;                     // the frame that is being prepared, in NTSC frames whatever the console is
extern u16 pal_console;
extern u16 cram[64], fade;          // colours as they should be, and 0 black ... 8 all of it
extern s16 hscroll[LINES][2];       // plane A, plane B
extern s16 vscroll[20][2];
extern u16 spare_lines;             // how much time the last frame had left

void video_init(void);
void video_start(u16 at);            // this is where the song begins
extern bool keep_sprites;            // the next frame() shows the sprites of the last one again
bool frame(void);                   // waits for the bar, sends everything that is queued, moves "now" on
void queue(const void* from, u16 to, u16 bytes);        // in order, as much per frame as there is room for
bool queue_empty(void);
void queue_wait(void);              // frames in black until all is sent
void put_map(const u16* map, u16 plane, u16 x, u16 y, u16 w, u16 h);
void fill_map(u16 plane, u16 y, u16 h, u16 tile);
void clear_tiles(u16 to, u16 bytes);
void sprite(s16 x, s16 y, u16 size, u16 attr);          // x and y in the picture, 0-319 and 0-175
void hscroll_all(s16 a, s16 b);
u16  rnd(void);
extern const s8 sine[320];          // 127 high, 256 long, and a quarter more for the cosine
#define SIN(a) sine[(u8)(a)]
#define COS(a) sine[(u8)(a) + 64]
