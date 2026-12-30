/* LSQTUNE - choose which tune Laser Squad plays on its title screen.
 *
 *   LSQTUNE        list the tunes
 *   LSQTUNE 2      play tune 2 in place of the title music
 *   LSQTUNE OFF    put the original file back
 *
 * Run it in the game's folder. Only FRONTEND.ETD is changed. The original
 * is kept as FRONTEND.ORG.
 *
 * An .ETD file has 26 instruments of 18 bytes, a table of 256 positions of
 * 9 track numbers (one per OPL channel), 10 unused bytes, then the tracks of
 * 64 lines of 2 bytes. The game starts some tunes in the middle of a file.
 * The title music starts at position 0, so the positions are rotated here,
 * and the jump commands in the tracks are changed to match.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define DAT    "FRONTEND.ETD"
#define ORG    "FRONTEND.ORG"
#define TMP    "FRONTEND.TMP"
#define INTRO3 "INTRO3.EXE"
#define MAXETD 30000U           /* What the title screen can load */
#define TABLE  468U
#define TRACKS 2782U

typedef unsigned char byte;
typedef unsigned int  word;

static struct tune {
    const char *name, *file;
    long offset;                /* Tunes inside INTRO3.EXE */
    word size;                  /* 0: the whole file */
    byte start;                 /* First position */
    const char *length;
} tunes[] = {
    {"title screen",              ORG,                       0,    0,  0, "1:55, then repeats"},
    {"mission 1 intro, part 1",   "INT1GRA\\INTROMUS.ETD",   0,    0,  1, "1:01, then repeats"},
    {"mission 1 intro, part 2",   "INT1GRA\\INTROMUS.ETD",   0,    0, 14, "1:32, then repeats"},
    {"mission 1 intro, part 3",   "INT1GRA\\INTROMUS.ETD",   0,    0, 30, "0:45, then repeats"},
    {"mission 1 intro, part 4",   "INT1GRA\\INTROMUS.ETD",   0,    0, 39, "0:05, then stops"},
    {"mission 1 intro, part 5",   "INT1GRA\\INTROMUS.ETD",   0,    0, 26, "0:29, then stops"},
    {"mission 2 intro, part 1",   "INT2GRA\\INT2MUS.ETD",    0,    0,  1, "1:10, then repeats"},
    {"mission 2 intro, part 2",   "INT2GRA\\INT2MUS.ETD",    0,    0, 11, "0:42, then repeats"},
    {"mission 2 intro, part 3",   "INT2GRA\\INT2MUS.ETD",    0,    0, 23, "1:01, then repeats"},
    {"mission 2 intro, part 4",   "INT2GRA\\INT2MUS.ETD",    0,    0, 30, "0:08, then repeats"},
    {"mission 3 intro",           INTRO3, 0x20E30L, 4830,  0, "0:27, then repeats"},
    {"mission 4 intro",           INTRO3, 0x2210EL, 4446,  0, "0:27, then repeats"},
    {"mission 5 intro",           INTRO3, 0x2326CL, 4190,  0, "0:23, then repeats"},
    {"squad selection",           "SELECT.ETD",              0,    0,  0, "0:18, then repeats"},
    {"equipment",                 "PICKSTUF.ETD",            0,    0,  0, "4:20, then repeats"},
    {"victory",                   "VICTORY.ETD",             0,    0,  1, "1:07, then repeats"}
};
#define TUNES (sizeof tunes / sizeof tunes[0])

static byte etd[MAXETD + 1], turned[256 * 9];

static void fail(const char *what, const char *file)
{
    printf("LSQTUNE: %s %s\n", what, file);
    exit(1);
}

/* Read a tune file and check that it looks like one. Return its size. */
static word load(const char *name, long offset, word size)
{
    FILE *f = fopen(name, "rb");
    word n, i, tracks;

    if (!f) fail("can't open", name);
    if (fseek(f, offset, SEEK_SET)) fail("can't read", name);
    n = fread(etd, 1, size ? size : MAXETD + 1, f);
    if (ferror(f)) fail("can't read", name);
    fclose(f);
    if (n > MAXETD || n <= TRACKS || (n - TRACKS) % 128 || (size && n != size))
        fail("not the expected version of", name);
    tracks = (n - TRACKS) / 128;
    for (i = 0; i < 9 * 40; i++)
        if (etd[TABLE + i] >= tracks) fail("not the expected version of", name);
    for (i = 0; i < 7; i++)
        if (etd[i] < 0x20 || etd[i] > 0x7E) fail("not the expected version of", name);
    return n;
}

/* Write the file under a temporary name, then give it its real name. */
static void save(const char *name, word size)
{
    FILE *f = fopen(TMP, "wb");
    if (!f) fail("can't create", TMP);
    if (fwrite(etd, 1, size, f) != size) {
        fclose(f);
        remove(TMP);
        fail("disk full? can't write", name);
    }
    if (fclose(f)) {
        remove(TMP);
        fail("disk full? can't write", name);
    }
    remove(name);
    if (rename(TMP, name)) fail("can't write", name);
}

static int exists(const char *name)
{
    FILE *f = fopen(name, "rb");
    if (f) fclose(f);
    return f != NULL;
}

static void start_at(byte start, word size)
{
    word i;
    for (i = 0; i < sizeof turned; i++)
        turned[i] = etd[TABLE + (i + 9U * start) % sizeof turned];
    memcpy(etd + TABLE, turned, sizeof turned);
    for (i = TRACKS; i < size; i += 2)
        if (etd[i + 1] >> 1 == 0x7E) etd[i] -= start;       /* Jump */
}

static void list(void)
{
    word i;
    printf("Laser Squad tunes:\n\n");
    for (i = 0; i < TUNES; i++)
        printf("  %2u  %-24s%s\n", i + 1, tunes[i].name, tunes[i].length);
    printf("\nLSQTUNE 2    play tune 2 on the title screen\n"
           "LSQTUNE OFF  put the original title music back\n");
}

int main(int argc, char **argv)
{
    struct tune *t;
    word size, id;

    if (argc != 2) { list(); return 1; }
    if (!stricmp(argv[1], "OFF")) {
        if (!exists(ORG)) { printf("The original music is already in place.\n"); return 0; }
        size = load(ORG, 0, 0);
        save(DAT, size);
        printf("The original music is back.\n");
        return 0;
    }
    id = atoi(argv[1]);
    if (id < 1 || id > TUNES) { list(); return 1; }
    if (!exists(ORG)) {
        size = load(DAT, 0, 0);
        save(ORG, size);
    }
    t = &tunes[id - 1];
    size = load(t->file, t->offset, t->size);
    start_at(t->start, size);
    save(DAT, size);
    printf("The title screen will now play tune %u, %s (%s).\n", id, t->name, t->length);
    return 0;
}
