#pragma once
#include "video.h"
#include "rooms.h"
#include "faces.h"
#include "world.h"
#include "score.h"
#include "tables.h"
#define AT(track)  track[now >> 1]              // the score has 30 values a second
typedef struct { const u32 *tiles; const u16* map; } Room;
typedef struct { const u32 *tiles; const u16* map; const u32 *mouths, *eyes; u16 n; } Pose;
typedef struct { const u32 *tiles; const u16* map; u16 n; } Card;

// canvas.c: a drawing board in RAM. Its tiles stand in columns, so that a pixel further down is always 4 bytes further on
extern u8 canvas[20480];
void canvas_open(u16 cols, u16 rows, u16 tile, u16 plane, u16 x, u16 y, u16 attr);
void canvas_send(u16 from_col, u16 cols);
void canvas_wave_erase(u8* old, u16 x, u16 n);
void canvas_wave(u8* old, u16 x, u16 n, s16 y, u16 phase, s16 step, u16 amp, u8 edge, u8 core);     // x and n in pairs of pixels
typedef struct { u16 n; u16 at[192]; } Dots;
void ring_erase(Dots* d, u8 keep);
void ring_draw(Dots* d, s16 cx, s16 cy, s16 r, const s16 lobes[4], u16 turn, u8 colour);

void set_pal(u16 line, const u16* words, u16 n);
void mix_pal(u16 first, u16 n, u16 a, u16 b, u16 u);    // a ramp from colour a to colour b, u of 16 bright
u16  scale(u16 colour, u16 u);                          // 0-16
u16  blend(u16 a, u16 b, u16 u);                        // 0-16
void stars(u16 pal);                                    // glints of the PSG
void black(u16 frames);
#define RGB(r, g, b) ((b) << 9 | (g) << 5 | (r) << 1)

void film(void);
