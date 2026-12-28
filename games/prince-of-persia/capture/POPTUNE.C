/* POPTUNE - choose which tune Prince of Persia plays first (its main theme).
 *
 *   POPTUNE        list the tunes
 *   POPTUNE 24     play tune 24 in place of the main theme
 *   POPTUNE OFF    put the original file back
 *
 * Run it in the game's folder. Only MIDISND2.DAT is changed. The original
 * is kept as MIDISND2.ORG, and every swap starts from that copy.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define DAT1   "MIDISND1.DAT"
#define DAT2   "MIDISND2.DAT"
#define ORG    "MIDISND2.ORG"
#define TMP    "MIDISND2.TMP"
#define MAXDAT 60000U
#define THEME  10054U

typedef unsigned char  byte;
typedef unsigned short word;

struct dat { byte *b; word size, table, count; };

static struct { int id; const char *name; } names[] = {
    {24, "death"},              {25, "presentation"},
    {26, "embrace"},            {27, "cutscene 2 4 6 12"},
    {28, "death in fight"},     {29, "meet Jaffar"},
    {30, "big potion"},         {32, "shadow"},
    {33, "small potion"},       {35, "cutscene 8 9"},
    {36, "out of time"},        {37, "victory"},
    {39, "low weight"},         {40, "cutscene 12 short time"},
    {41, "end of level"},       {43, "victory over Jaffar"},
    {50, "story 2 princess"},   {52, "story 4 Jaffar leaves"},
    {53, "story 3 Jaffar comes"}, {54, "main theme"},
    {55, "story 1 absence"},    {56, "ending"}
};
#define NAMES (sizeof names / sizeof names[0])

static void fail(const char *what, const char *file)
{
    printf("POPTUNE: %s %s\n", what, file);
    exit(1);
}

static word get(const byte *p)         { return p[0] | (word)p[1] << 8; }
static void put(byte *p, word v)       { p[0] = (byte)v; p[1] = (byte)(v >> 8); }
static byte *entry(struct dat *d, word i) { return d->b + d->table + 2 + 8 * i; }

/* Read a .DAT file and check its table and every checksum. */
static void load(const char *name, struct dat *d)
{
    FILE *f = fopen(name, "rb");
    word i, j;

    if (!f) fail("can't open", name);
    d->b = malloc(MAXDAT);
    if (!d->b) fail("not enough memory for", name);
    d->size = fread(d->b, 1, MAXDAT, f);
    if (ferror(f) || fgetc(f) != EOF) fail("can't read all of", name);
    fclose(f);
    if (d->size < 8 || get(d->b + 2)) fail("not a game sound file:", name);
    d->table = get(d->b);
    if (d->table < 6 || d->table > d->size - 2)
        fail("not a game sound file:", name);
    d->count = get(d->b + d->table);
    if (d->count > 200 || 2 + 8 * d->count > d->size - d->table)
        fail("not a game sound file:", name);
    for (i = 0; i < d->count; i++) {
        byte *e = entry(d, i), sum = 0;
        word off = get(e + 2), len = get(e + 6);
        if (get(e + 4) || off >= d->table || len >= d->table - off)
            fail("damaged file:", name);
        for (j = 0; j <= len; j++) sum += d->b[off + j];
        if (sum != 0xFF) fail("wrong checksum in", name);
    }
}

static byte *find(struct dat *d, word id)
{
    word i;
    for (i = 0; i < d->count; i++)
        if (get(entry(d, i)) == id) return entry(d, i);
    return NULL;
}

/* Write a whole file under a temporary name, then give it its real name. */
static void save(const char *name, const byte *head, word nhead,
                 const byte *mid, word nmid, const byte *tail, word ntail)
{
    FILE *f = fopen(TMP, "wb");
    if (!f) fail("can't create", TMP);
    if (fwrite(head, 1, nhead, f) != nhead ||
        fwrite(mid, 1, nmid, f) != nmid ||
        fwrite(tail, 1, ntail, f) != ntail || fclose(f)) {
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

static void list(void)
{
    word i;
    printf("Prince of Persia tunes:\n\n");
    for (i = 0; i < NAMES; i += 2) {
        printf("  %d %-24s", names[i].id, names[i].name);
        if (i + 1 < NAMES) printf("  %d %s", names[i + 1].id, names[i + 1].name);
        printf("\n");
    }
    printf("\nPOPTUNE 24   play tune 24 first, in place of the main theme\n"
           "POPTUNE OFF  put the original music back\n");
}

int main(int argc, char **argv)
{
    struct dat one, two;
    byte *from, *theme;
    const char *name = "";
    word i, off, len, id, table;

    if (argc != 2) { list(); return 1; }
    if (!stricmp(argv[1], "OFF")) {
        if (!exists(ORG)) { printf("The original music is already in place.\n"); return 0; }
        load(ORG, &two);
        save(DAT2, two.b, two.size, two.b, 0, two.b, 0);
        printf("The original music is back.\n");
        return 0;
    }
    id = atoi(argv[1]);
    for (i = 0; i < NAMES; i++) if (names[i].id == id) name = names[i].name;
    if (!*name) { list(); return 1; }

    if (exists(ORG)) load(ORG, &two);
    else {
        load(DAT2, &two);
        save(ORG, two.b, two.size, two.b, 0, two.b, 0);
    }
    theme = find(&two, THEME);
    if (!theme) fail("no main theme in", DAT2);
    from = find(&two, id + 10000U);
    if (from) {
        off = get(from + 2); len = get(from + 6);
        one = two;
    } else {
        load(DAT1, &one);
        from = find(&one, id + 10000U);
        if (!from) fail("that tune is not in", DAT1);
        off = get(from + 2); len = get(from + 6);
    }
    /* Keep the file as it is, add the tune before the table, and point the
       main theme's entry at it. */
    table = two.table;
    if ((unsigned long)table + len + 1 > 0xFFFFUL) fail("too big:", DAT2);
    put(theme + 2, table);
    put(theme + 6, len);
    put(two.b, table + len + 1);
    save(DAT2, two.b, table, one.b + off, len + 1,
         two.b + table, two.size - table);
    printf("The game will now play tune %d (%s) first.\n", id, name);
    return 0;
}
