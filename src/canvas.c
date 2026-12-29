#include "film.h"
u8 canvas[20480];
static u16 cols_, rows_, stride, tile_; static u16 col_of[160];
static u16 grid[64];

void canvas_open(u16 cols, u16 rows, u16 tile, u16 plane, u16 x, u16 y, u16 attr)
{
    cols_ = cols; rows_ = rows; stride = rows * 32; tile_ = tile;
    for (u16 i = 0; i < 160; i++) col_of[i] = (i >> 2) * stride + (i & 3);
    memset(canvas, 0, sizeof canvas);
    queue_wait(); clear_tiles(tile * 32, cols * rows * 32);
    for (u16 r = 0; r < rows; r++)
    {
        queue_wait(); for (u16 c = 0; c < cols; c++) grid[c] = (tile + c * rows + r) | attr;
        queue(grid, plane + ((y + r) * 64 + x) * 2, cols * 2);
    }
    queue_wait();
}
void canvas_send(u16 from, u16 cols) { queue(canvas + from * stride, tile_ * 32 + from * stride, cols * stride); }

void canvas_wave_erase(u8* old, u16 x, u16 n)
{
    const u16* c = col_of + x; u8 was = *old;
    while (n--)
    {
        u8 y = *old++; u8* p = canvas + *c++; if (y == 255) { was = y; continue; }
        if (was == 255) was = y;
        u8 lo = y, hi = was; if (hi < lo) { lo = was; hi = y; }
        p += (lo - 1) << 2; for (u16 k = hi - lo + 3; k; k--) { *p = 0; p += 4; } was = y;
    }
}
// one line of light. Where it is steep, the gap to the last column is filled
void canvas_wave(u8* old, u16 x, u16 n, s16 y0, u16 phase, s16 step, u16 amp, u8 edge, u8 core)
{
    const u16* c = col_of + x; const s8* t = wave_tab + (amp << 8); u8 was = y0 + t[phase >> 8];
    while (n--)
    {
        u8 y = y0 + t[phase >> 8]; phase += step; u8* p = canvas + *c++; u8 lo = y, hi = was; if (hi < lo) { lo = was; hi = y; }
        p += (lo - 1) << 2; *p = edge; p += 4; for (u16 k = hi - lo + 1; k; k--) { *p = core; p += 4; } *p = edge; *old++ = y; was = y;
    }
}

void ring_erase(Dots* d, u8 keep) { u16* a = d->at; for (u16 n = d->n; n; n--) canvas[*a++] &= keep; d->n = 0; }
// r(angle) = r + sum of four standing waves with 3, 5, 8 and 13 lobes: the partials of the bell
void ring_draw(Dots* d, s16 cx, s16 cy, s16 r, const s16 lobes[4], u16 turn, u8 colour)
{
    const s8* t[4]; u8 a[4]; static const u8 k[4] = { 3, 5, 8, 13 };
    for (u16 i = 0; i < 4; i++) { s16 l = lobes[i]; a[i] = l < 0 ? 128 + 64 : 64; t[i] = wave_tab + ((l < 0 ? -l : l) << 8); }
    const s8 *t0 = t[0], *t1 = t[1], *t2 = t[2], *t3 = t[3]; u8 a0 = a[0], a1 = a[1], a2 = a[2], a3 = a[3]; u8 th = turn; u16* out = d->at; u16 h = rows_ * 8 - 1, w = cols_ * 4;
    for (u16 n = 128; n; n--)
    {
        s16 q = r + t0[a0] + t1[a1] + t2[a2] + t3[a3]; a0 += 3 * 2; a1 += 5 * 2; a2 += 8 * 2; a3 += 13 * 2; th += 2;
        if (q < 0) q = 0; else if (q > 127) q = 127;
        const s8* p = polar + (q << 7) + (q << 7); u16 y = cy + p[(u8)(th - 64)], x = (u16)(cx + p[th]) >> 1;
        if (y < h && x < w) { u16 o = col_of[x] + (y << 2); canvas[o] |= colour; *out++ = o; }
    }
    (void) k; d->n = out - d->at;
}
