#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

/* 수도 요금 청구 프로그램 (32장, 12단계 예제 "레거시 업무 시스템")
 * 모든 고객·요금·데이터는 가상이다.
 *
 *   wbill list  <고객파일>
 *   wbill check <고객파일>
 *   wbill bill  <고객파일> <검침파일> <YYYYMM> [-o <CSV파일>]
 *
 * 고객파일: 16바이트 머리 + 48바이트 고객 레코드 × count (리틀 엔디언)
 *   머리 : magic "WBC1", version(u16, 2 또는 3), count(u16, 최대 500),
 *          created(u32, YYYYMMDD), checksum(u32)
 *   checksum = (레코드 영역 모든 바이트의 합) XOR 0x5A5A5A5A
 *   버전 2 파일은 세대수와 지난달 청구액을 쓰지 않는다(세대수 1, 청구액 0으로 본다).
 *
 * 검침파일: 한 줄에 "<고객번호> <이번 검침값>". '#'로 시작하는 줄과 형식이 틀린 줄은 건너뛴다.
 *           같은 고객이 여러 번 나오면 마지막 줄을 쓴다.
 *
 * 요금 규칙 (원 단위 정수, 나눗셈은 버림)
 *   사용량   : 이번 - 지난. 이번 < 지난이면 지난이 9000 이상일 때만 계량기 한 바퀴(+10000)로 보고
 *              아니면 오류. 검침값이 9999를 넘으면 오류.
 *   사용요금 : 업종별 누진. 가정용은 구간 경계 × 세대수(0이면 1), 7·8월은 첫 구간 20 → 25
 *              가정 H : ~20 430, ~30 570, 초과 840
 *              일반 G : ~50 1050, ~300 1300, 초과 1550
 *              욕탕 B : 690 단일
 *   기본요금 : 계량기 구경 ~15 1080, ~20 1700, ~25 3100, ~32 6800, ~40 12400, 초과 25000
 *   다자녀   : 가정용만 사용요금 20% 감액
 *   상수도요금 = 기본 + 사용. 복지 감면이면 50% 감액(최대 10000)
 *   하수도   : 사용량 × 360 (욕탕 210)
 *   물이용부담금 : 사용량 × 170 (복지 감면이면 면제)
 *   당월요금 = 상수도 + 하수도 + 부담금. 자동이체이고 10000 이상이면 200 할인. 10원 미만 버림
 *   체납액 > 0 : 가산금 = 체납액 × 3 / 100. 청구액 = 당월 + 체납 + 가산금
 *   체납액 < 0 : 선납. 청구액 = 당월 + 체납(0 미만이면 0), 표시 CREDIT
 *   표시 : ROLL(한 바퀴) LEAK?(버전 3, 지난달 청구액의 2배 초과) SUSPEND(체납 3개월 이상) CREDIT
 */

#define MAX_CUST 500
#define MAX_READ 2000
#define CHECK_KEY 0x5A5A5A5Au

#define F_WELFARE  0x01
#define F_MULTI    0x02
#define F_AUTOPAY  0x04
#define F_CLOSED   0x80

struct header {
    char magic[4];
    uint16_t version;
    uint16_t count;
    uint32_t created;
    uint32_t checksum;
};

struct customer {
    uint32_t id;
    char name[20];
    uint8_t type;
    uint8_t meter;
    uint8_t flags;
    uint8_t households;
    uint32_t prev;
    int32_t arrears;
    uint16_t arrears_months;
    uint16_t reserved;
    uint32_t last_bill;
    uint32_t pad;
};

struct reading {
    uint32_t id;
    uint32_t value;
};

struct bill {
    unsigned usage;
    long water, sewer, levy, current, arrears, surcharge, total;
    char note[40];
};

static struct header hdr;
static struct customer cust[MAX_CUST];
static struct reading reads[MAX_READ];
static int nreads;

static const unsigned home_lim[] = { 20, 30, 0 };
static const int home_rate[] = { 430, 570, 840 };
static const unsigned gen_lim[] = { 50, 300, 0 };
static const int gen_rate[] = { 1050, 1300, 1550 };

static uint32_t calc_checksum(int count)
{
    const unsigned char *p = (const unsigned char *)cust;
    uint32_t sum = 0;
    for (size_t i = 0; i < (size_t)count * sizeof(struct customer); i++)
        sum += p[i];
    return sum ^ CHECK_KEY;
}

/* 0: 정상, 그 밖: 오류 메시지를 출력한 뒤의 종료 코드 */
static int load_customers(const char *path)
{
    FILE *f = fopen(path, "rb");
    if (f == NULL) {
        fprintf(stderr, "cannot open %s\n", path);
        return 2;
    }
    if (fread(&hdr, sizeof hdr, 1, f) != 1 || memcmp(hdr.magic, "WBC1", 4) != 0) {
        fprintf(stderr, "not a customer file\n");
        fclose(f);
        return 3;
    }
    if (hdr.version != 2 && hdr.version != 3) {
        fprintf(stderr, "unsupported version %u\n", hdr.version);
        fclose(f);
        return 3;
    }
    if (hdr.count > MAX_CUST) {
        fprintf(stderr, "too many customers (%u)\n", hdr.count);
        fclose(f);
        return 3;
    }
    if (fread(cust, sizeof(struct customer), hdr.count, f) != hdr.count) {
        fprintf(stderr, "truncated file\n");
        fclose(f);
        return 3;
    }
    fclose(f);
    if (hdr.version == 2) {
        for (int i = 0; i < hdr.count; i++) {
            cust[i].households = 1;
            cust[i].last_bill = 0;
        }
    }
    return 0;
}

static void fmt_won(long v, char *out)
{
    char tmp[32];
    int n, j = 0, k = 0;
    if (v < 0) {
        out[k++] = '-';
        v = -v;
    }
    n = sprintf(tmp, "%ld", v);
    for (int i = 0; i < n; i++) {
        if (i > 0 && (n - i) % 3 == 0)
            out[k++] = ',';
        out[k++] = tmp[j++];
    }
    out[k] = '\0';
}

static char type_char(uint8_t type)
{
    switch (type) {
    case 1: return 'H';
    case 2: return 'G';
    case 3: return 'B';
    default: return '?';
    }
}

static int cmd_list(void)
{
    char won[32];
    printf("file version %u, %u customers, created %04u-%02u-%02u\n",
           hdr.version, hdr.count, hdr.created / 10000, hdr.created / 100 % 100, hdr.created % 100);
    printf("ID        NAME                 TYPE METER HH FLAGS PREV  ARREARS\n");
    for (int i = 0; i < hdr.count; i++) {
        const struct customer *c = &cust[i];
        char flags[5] = "----";
        if (c->flags & F_WELFARE) flags[0] = 'W';
        if (c->flags & F_MULTI)   flags[1] = 'M';
        if (c->flags & F_AUTOPAY) flags[2] = 'A';
        if (c->flags & F_CLOSED)  flags[3] = 'X';
        fmt_won(c->arrears, won);
        printf("%08u  %-20.20s %c    %3u   %2u %s  %04u  %s\n",
               c->id, c->name, type_char(c->type), c->meter, c->households, flags, c->prev, won);
    }
    return 0;
}

static int cmd_check(void)
{
    uint32_t sum = calc_checksum(hdr.count);
    if (sum != hdr.checksum) {
        printf("checksum BAD stored %08x computed %08x\n", hdr.checksum, sum);
        return 4;
    }
    printf("checksum OK %08x, %u records\n", sum, hdr.count);
    return 0;
}

static int load_readings(const char *path)
{
    char line[128];
    FILE *f = fopen(path, "r");
    if (f == NULL) {
        fprintf(stderr, "cannot open %s\n", path);
        return -1;
    }
    nreads = 0;
    while (fgets(line, sizeof line, f) != NULL) {
        unsigned id, value;
        if (line[0] == '#')
            continue;
        if (sscanf(line, "%u %u", &id, &value) != 2)
            continue;
        if (nreads >= MAX_READ)
            break;
        reads[nreads].id = id;
        reads[nreads].value = value;
        nreads++;
    }
    fclose(f);
    return nreads;
}

static int find_reading(uint32_t id, uint32_t *value)
{
    int found = 0;
    for (int i = 0; i < nreads; i++) {
        if (reads[i].id == id) {
            *value = reads[i].value;
            found = 1;
        }
    }
    return found;
}

static long tier_charge(unsigned use, const unsigned *lim, const int *rate, int n, unsigned mult)
{
    long sum = 0;
    unsigned low = 0;
    for (int i = 0; i < n && use > low; i++) {
        unsigned top = (i == n - 1) ? use : lim[i] * mult;
        unsigned part = (use < top ? use : top) - low;
        sum += (long)part * rate[i];
        low = top;
    }
    return sum;
}

static long basic_charge(uint8_t meter)
{
    if (meter <= 15) return 1080;
    if (meter <= 20) return 1700;
    if (meter <= 25) return 3100;
    if (meter <= 32) return 6800;
    if (meter <= 40) return 12400;
    return 25000;
}

static void add_note(char *note, const char *word)
{
    if (note[0] != '\0')
        strcat(note, "|");
    strcat(note, word);
}

/* 0: 정상, 그 밖: 오류 문구 */
static const char *calc_bill(const struct customer *c, uint32_t value, int month, struct bill *b)
{
    long usage_fee, discount;
    memset(b, 0, sizeof *b);
    if (value > 9999)
        return "BAD READING";
    if (value >= c->prev) {
        b->usage = value - c->prev;
    } else if (c->prev >= 9000) {
        b->usage = value + 10000 - c->prev;
        add_note(b->note, "ROLL");
    } else {
        return "REVERSE";
    }

    switch (c->type) {
    case 1: {
        unsigned lim[3] = { home_lim[0], home_lim[1], home_lim[2] };
        unsigned hh = c->households ? c->households : 1;
        if (month == 7 || month == 8)
            lim[0] = 25;
        usage_fee = tier_charge(b->usage, lim, home_rate, 3, hh);
        if (c->flags & F_MULTI)
            usage_fee -= usage_fee * 20 / 100;
        break;
    }
    case 2:
        usage_fee = tier_charge(b->usage, gen_lim, gen_rate, 3, 1);
        break;
    case 3:
        usage_fee = (long)b->usage * 690;
        break;
    default:
        return "BAD TYPE";
    }

    b->water = basic_charge(c->meter) + usage_fee;
    if (c->flags & F_WELFARE) {
        discount = b->water * 50 / 100;
        if (discount > 10000)
            discount = 10000;
        b->water -= discount;
    }
    b->sewer = (long)b->usage * (c->type == 3 ? 210 : 360);
    b->levy = (c->flags & F_WELFARE) ? 0 : (long)b->usage * 170;

    b->current = b->water + b->sewer + b->levy;
    if ((c->flags & F_AUTOPAY) && b->current >= 10000)
        b->current -= 200;
    b->current = b->current / 10 * 10;

    if (c->last_bill > 0 && b->current > 2L * c->last_bill)
        add_note(b->note, "LEAK?");
    if (c->arrears_months >= 3)
        add_note(b->note, "SUSPEND");

    b->arrears = c->arrears;
    if (c->arrears > 0) {
        b->surcharge = (long)c->arrears * 3 / 100;
        b->total = b->current + c->arrears + b->surcharge;
    } else {
        b->total = b->current + c->arrears;
        if (c->arrears < 0)
            add_note(b->note, "CREDIT");
        if (b->total < 0)
            b->total = 0;
    }
    return NULL;
}

static int cmd_bill(const char *rpath, const char *ym, const char *csv)
{
    int year, month, billed = 0, closed = 0, unread = 0, errors = 0;
    long grand = 0;
    FILE *out = NULL;
    char w[32], s[32], l[32], a[32], t[32];

    if (strlen(ym) != 6 || sscanf(ym, "%4d%2d", &year, &month) != 2 ||
        year < 1990 || month < 1 || month > 12) {
        fprintf(stderr, "bad billing month %s\n", ym);
        return 1;
    }
    if (calc_checksum(hdr.count) != hdr.checksum) {
        fprintf(stderr, "data file damaged, run check\n");
        return 4;
    }
    if (load_readings(rpath) < 0)
        return 2;
    if (csv != NULL) {
        out = fopen(csv, "w");
        if (out == NULL) {
            fprintf(stderr, "cannot write %s\n", csv);
            return 2;
        }
        fprintf(out, "id,month,type,usage,water,sewer,levy,arrears,surcharge,total,note\n");
    }

    printf("WBILL 1.3  billing month %04d-%02d\n", year, month);
    printf("ID        T  USE    WATER    SEWER    LEVY   ARREARS     TOTAL  NOTE\n");
    for (int i = 0; i < hdr.count; i++) {
        const struct customer *c = &cust[i];
        struct bill b;
        uint32_t value = 0;
        const char *err;

        if (c->flags & F_CLOSED) {
            closed++;
            continue;
        }
        if (!find_reading(c->id, &value)) {
            printf("%08u  NO READING\n", c->id);
            unread++;
            continue;
        }
        err = calc_bill(c, value, month, &b);
        if (err != NULL) {
            printf("%08u  ERROR %s\n", c->id, err);
            errors++;
            continue;
        }
        fmt_won(b.water, w);
        fmt_won(b.sewer, s);
        fmt_won(b.levy, l);
        fmt_won(b.arrears + b.surcharge, a);
        fmt_won(b.total, t);
        printf("%08u  %c %4u %8s %8s %7s %9s %9s  %s\n",
               c->id, type_char(c->type), b.usage, w, s, l, a, t, b.note);
        if (out != NULL)
            fprintf(out, "%08u,%04d%02d,%c,%u,%ld,%ld,%ld,%ld,%ld,%ld,%s\n",
                    c->id, year, month, type_char(c->type), b.usage, b.water, b.sewer, b.levy,
                    b.arrears, b.surcharge, b.total, b.note);
        billed++;
        grand += b.total;
    }
    if (out != NULL)
        fclose(out);
    fmt_won(grand, t);
    printf("customers %u  billed %d  closed %d  unread %d  error %d\n",
           hdr.count, billed, closed, unread, errors);
    printf("total charged %s\n", t);
    return 0;
}

static void usage(void)
{
    fprintf(stderr, "WBILL 1.3 water billing\n"
                    "usage: wbill list  <customer file>\n"
                    "       wbill check <customer file>\n"
                    "       wbill bill  <customer file> <reading file> <YYYYMM> [-o <csv file>]\n");
}

int main(int argc, char **argv)
{
    int rc;
    if (argc < 3) {
        usage();
        return 1;
    }
    if (strcmp(argv[1], "list") == 0 && argc == 3) {
        if ((rc = load_customers(argv[2])) != 0)
            return rc;
        return cmd_list();
    }
    if (strcmp(argv[1], "check") == 0 && argc == 3) {
        if ((rc = load_customers(argv[2])) != 0)
            return rc;
        return cmd_check();
    }
    if (strcmp(argv[1], "bill") == 0 && (argc == 5 || (argc == 7 && strcmp(argv[5], "-o") == 0))) {
        if ((rc = load_customers(argv[2])) != 0)
            return rc;
        return cmd_bill(argv[3], argv[4], argc == 7 ? argv[6] : NULL);
    }
    usage();
    return 1;
}
