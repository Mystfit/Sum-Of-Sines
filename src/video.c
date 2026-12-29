#include "video.h"
#define CTRL (*(vu32*) 0xC00004)
#define CTRLW (*(vu16*) 0xC00004)
#define DATA (*(vu16*) 0xC00000)
#define REG(r, v) (CTRLW = 0x8000 | (r) << 8 | (u8)(v))

vu16 vcount; u16 now, pal_console, cram[64], fade = 8, spare_lines;
static vu16 blank; static u32 clock_;
s16 hscroll[LINES][2], vscroll[20][2];
static u16 sent[64], was = 0xFFFF;
typedef struct { const u8* from; u16 to, bytes; } Job;
#define JOBS 128
static Job jobs[JOBS]; static u16 job_in, job_out;
typedef struct { s16 y; u8 size, link; u16 attr; s16 x; } Spr;
static Spr sprites[80]; static u16 sprite_n;

#define DISPLAY_ON  0x74            // display, vertical interrupt, DMA
#define DISPLAY_OFF 0x34

// Line interrupts come at the end of lines 22, 45, 54 ... 198. The handler asks the chip where the beam is instead of counting: a DMA
// can hold two interrupts back, and then they arrive in the wrong order. The display is switched in the border between two lines.
static void border(u16 v) { vu16* p = &CTRLW; while (*p & 4) ; while (!(*p & 4)) ; *p = 0x8100 | v; }
HINTERRUPT_CALLBACK hint(void)
{
    u8 line = *(vu16*) 0xC00008 >> 8;
    if (line >= 20 && line < 30) { REG(10, 8); border(DISPLAY_ON); }
    else if (line >= 196 && line < 206) { border(DISPLAY_OFF); blank = 1; }
}
static void vint(void) { REG(10, 22); vcount++; }

static void dma(const u8* from, u32 command, u16 bytes)
{
    static vu32 go;
    u32 a = (u32) from >> 1; u16 n = bytes >> 1;
    CTRLW = 0x9300 | (n & 255); CTRLW = 0x9400 | n >> 8;
    CTRLW = 0x9500 | (a & 255); CTRLW = 0x9600 | (a >> 8 & 255); CTRLW = 0x9700 | (a >> 16 & 127);
    go = command; asm volatile ("move.l %1,(%0)" : : "a" (0xC00004), "m" (go) : "cc");      // from RAM, and in one instruction: an interrupt can't come between
}
#define VRAM(a)  (0x40000080 | (u32)((a) & 0x3FFF) << 16 | (a) >> 14)
#define CRAM(a)  (0xC0000080 | (u32)(a) << 16)
#define VSRAM(a) (0x40000090 | (u32)(a) << 16)

void queue(const void* from, u16 to, u16 bytes)
{
    const u8* p = from;
    while (bytes)
    {
        u16 n = bytes, room = 0x20000 - ((u32) p & 0x1FFFF) > 0xFFFE ? 0xFFFE : 0x20000 - ((u32) p & 0x1FFFF);      // DMA can't cross a 128 KB line
        if (n > room) n = room;
        if (n > 2048) n = 2048;                             // small pieces fill the bars better
        u16 next = (job_in + 1) % JOBS;
        while (next == job_out) frame();
        jobs[job_in] = (Job) { p, to, n }; job_in = next; p += n; to += n; bytes -= n;
    }
}
bool queue_empty(void) { return job_in == job_out; }
void queue_wait(void) { while (!queue_empty()) frame(); }

void put_map(const u16* map, u16 plane, u16 x, u16 y, u16 w, u16 h) { for (u16 r = 0; r < h; r++) queue(map + r * w, plane + ((y + r) * 64 + x) * 2, w * 2); }
static u16 line_of[64];
void fill_map(u16 plane, u16 y, u16 h, u16 tile)
{
    queue_wait(); for (u16 i = 0; i < 64; i++) line_of[i] = tile;
    for (u16 r = 0; r < h; r++) queue(line_of, plane + (y + r) * 128, 128);
    queue_wait();
}
static const u16 zeros[1024] = { 0 };
void clear_tiles(u16 to, u16 bytes) { while (bytes) { u16 n = bytes > 2048 ? 2048 : bytes; queue(zeros, to, n); to += n; bytes -= n; } }

void sprite(s16 x, s16 y, u16 size, u16 attr)
{
    if (sprite_n >= 80 || x < -31 || x > 319 || y < -31 || y > 175) return;
    Spr* s = &sprites[sprite_n++]; s->x = x + 128; s->y = y + 128 + TOP; s->size = size; s->link = sprite_n; s->attr = attr;
}
void hscroll_all(s16 a, s16 b) { u32 v = (u32) a << 16 | (u16) b; u32* p = (u32*) hscroll; for (u16 i = 0; i < LINES; i++) *p++ = v; }

static const u8 dim[9][8] = { { 0 }, { 0, 0, 0, 0, 1, 1, 1, 1 }, { 0, 0, 1, 1, 1, 1, 2, 2 }, { 0, 0, 1, 1, 2, 2, 2, 3 }, { 0, 1, 1, 2, 2, 3, 3, 4 }, { 0, 1, 1, 2, 3, 3, 4, 4 }, { 0, 1, 2, 2, 3, 4, 5, 5 }, { 0, 1, 2, 3, 4, 4, 5, 6 }, { 0, 1, 2, 3, 4, 5, 6, 7 } };

// Where the beam is, in lines since the top of this picture; the next picture just counts on. The chip's counter jumps back once in
// the border, so a value can mean two lines: it is the first one that is not before the last known line.
#define DMA_END 20                  // the Z80 wants the bus from line 26 of the next picture on
static u16 beam(u16 last)
{
    u16 v = *(vu16*) 0xC00008 >> 8;
    if (v >= last) { if (pal_console || v <= 0xEA) return v; }
    if (pal_console) { if (v < 3 && 256 + v >= last && last > 224) return 256 + v; if (v >= 0xCA && v + 57 >= last) return v + 57; return 313 + v; }
    if (v >= 0xE5 && v + 6 >= last) return v + 6; return 262 + v;
}
bool keep_sprites;
bool frame(void)
{
    static s16 vs[40];
    static Spr out[80]; static u16 out_n;
    // finish what belongs to the coming picture
    if (fade >= 8) for (u16 i = 0; i < 32; i++) ((u32*) sent)[i] = ((u32*) cram)[i];
    else { const u8* d = dim[fade]; for (u16 i = 0; i < 64; i++) { u16 c = cram[i]; sent[i] = d[c >> 9 & 7] << 9 | d[c >> 5 & 7] << 5 | d[c >> 1 & 7] << 1; } }
    for (u16 i = 0; i < 20; i++) { vs[2 * i] = vscroll[i][0] - TOP; vs[2 * i + 1] = vscroll[i][1] - TOP; }
    if (keep_sprites) { keep_sprites = FALSE; goto send; }
    out_n = sprite_n ? sprite_n : 1; if (!sprite_n) out[0] = (Spr) { 0, 0, 0, 0, 0 };
    for (u16 i = 0; i < sprite_n; i++) out[i] = sprites[i];
    out[out_n - 1].link = 0; sprite_n = 0;
send:;
    u16 hv = *(vu16*) 0xC00008 >> 8; spare_lines = blank ? 0 : (hv < 200 ? 200 - hv : 0);
    if (!(blank && hv >= 198 && hv < 212)) { blank = 0; while (!blank) ; }      // too late for this bar: take the next one
    blank = 0; u16 seen = vcount;

    s16 room = pal_console ? 26000 : 16400;                 // bytes: 205 a line
    dma((u8*) vs, VSRAM(0), 80); dma((u8*) hscroll, VRAM(V_HSCROLL + TOP * 4), LINES * 4); dma((u8*) out, VRAM(V_SPRITES), out_n * 8);
    room -= 128 + 80 + LINES * 4 + out_n * 8 + 200;
    // colours wait for the vertical interrupt: changing one shows as a dot where the beam is, and after the last line nobody sees it
    bool painted = FALSE; u16 line = 200, end = (pal_console ? 313 : 262) + DMA_END;
    while (TRUE)
    {
        if (!painted && vcount != seen) { dma((u8*) sent, CRAM(0), 128); painted = TRUE; }
        if (job_out != job_in && room >= (s16) jobs[job_out].bytes && (line = beam(line)) + jobs[job_out].bytes / 200 + 2 < end) { Job* j = &jobs[job_out]; dma(j->from, VRAM(j->to), j->bytes); room -= j->bytes + 60; job_out = (job_out + 1) % JOBS; }
        else if (painted) break;
    }
    REG(15, 2);
    // the picture that comes next belongs to the next vertical interrupt
    u16 v = vcount,  steps = was == 0xFFFF ? v : v - was; was = v;
    clock_ += pal_console ? (u32) steps * 78293 : (u32) steps << 16;        // a PAL frame is 1.19466 NTSC frames of the same crystal's clocks
    now = (clock_ >> 16) + 1; return steps > 1;
}

void video_start(u16 at) { SYS_disableInts(); vcount = 0; clock_ = (u32) at << 16; was = 0xFFFF; now = at; SYS_enableInts(); }

void video_init(void)
{
    pal_console = IS_PAL_SYSTEM ? 1 : 0;
    SYS_disableInts(); SYS_setVIntCallback(vint); SYS_setHIntCallback(hint);
    REG(0, 0x14); REG(1, DISPLAY_OFF); REG(2, V_PLANE_A >> 10); REG(3, 0); REG(4, V_PLANE_B >> 13); REG(5, V_SPRITES >> 9); REG(6, 0); REG(7, 0); REG(8, 0); REG(9, 0);
    REG(10, 22); REG(11, 0x07); REG(12, 0x81); REG(13, V_HSCROLL >> 10); REG(14, 0); REG(15, 2); REG(16, 0x01); REG(17, 0); REG(18, 0);
    CTRL = 0x40000000; for (u32 i = 0; i < 0x8000; i++) DATA = 0;
    CTRL = 0xC0000000; for (u16 i = 0; i < 64; i++) DATA = 0;
    SYS_setInterruptMaskLevel(0); SYS_enableInts();
}
static u16 seed = 1618;
u16 rnd(void) { seed ^= seed << 7; seed ^= seed >> 9; seed ^= seed << 8; return seed; }
