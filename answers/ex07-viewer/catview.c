#include <stdio.h>
#include <stdint.h>
#include <string.h>

/* 상품 카탈로그 파일 뷰어: catview <파일.cat>
 *
 * 파일 포맷 (리틀 엔디언, 책의 정답)
 *   헤더 32바이트
 *     0  char     magic[4]     "PCAT"
 *     4  uint16   version      2
 *     6  uint16   count        레코드 개수
 *     8  uint32   data_offset  첫 레코드 위치 (보통 32)
 *    12  uint32   checksum     data_offset부터 파일 끝까지 바이트 합 (32비트)
 *    16  char     title[16]    NUL로 채운 제목
 *   레코드 (12 + name_len 바이트, 가변 길이)
 *     0  uint32   id
 *     4  uint8    category     0 food / 1 book / 2 toy / 3 etc
 *     5  uint8    flags        bit0 SALE(10% 할인가 표시) / bit1 SOLDOUT
 *     6  uint16   name_len     1~64
 *     8  uint32   price        원
 *    12  char     name[name_len]  UTF-8, NUL 없음
 *
 * 종료 코드: 0 정상, 1 사용법, 2 파일 열기 실패, 3 포맷 오류
 */

#define CAT_MAGIC "PCAT"
#define CAT_VERSION 2
#define MAX_NAME 64
#define FLAG_SALE 0x01
#define FLAG_SOLDOUT 0x02

struct cat_header {
    char magic[4];
    uint16_t version;
    uint16_t count;
    uint32_t data_offset;
    uint32_t checksum;
    char title[16];
};

struct cat_record {
    uint32_t id;
    uint8_t category;
    uint8_t flags;
    uint16_t name_len;
    uint32_t price;
};

static const char *category_names[] = { "food", "book", "toy", "etc" };

static uint32_t sum_bytes(FILE *fp, long from)
{
    uint32_t sum = 0;
    int c;

    fseek(fp, from, SEEK_SET);
    while ((c = fgetc(fp)) != EOF)
        sum += (uint8_t)c;
    return sum;
}

static int read_header(FILE *fp, struct cat_header *h)
{
    if (fread(h, sizeof(*h), 1, fp) != 1)
        return -1;
    if (memcmp(h->magic, CAT_MAGIC, 4) != 0)
        return -1;
    return 0;
}

static void print_record(int index, const struct cat_record *r, const char *name)
{
    const char *cat = r->category < 4 ? category_names[r->category] : "?";

    printf("[%d] id=%u %-4s %8u", index, r->id, cat, r->price);
    if (r->flags & FLAG_SALE)
        printf(" sale=%u", r->price / 10 * 9);
    if (r->flags & FLAG_SOLDOUT)
        printf(" SOLDOUT");
    printf("  %s\n", name);
}

int main(int argc, char *argv[])
{
    struct cat_header h;
    struct cat_record r;
    char name[MAX_NAME + 1];
    char title[17];
    uint32_t total = 0;
    FILE *fp;
    int i;

    if (argc != 2) {
        printf("Usage: %s <file.cat>\n", argv[0]);
        return 1;
    }
    fp = fopen(argv[1], "rb");
    if (fp == NULL) {
        printf("Error: cannot open %s\n", argv[1]);
        return 2;
    }
    if (read_header(fp, &h) != 0) {
        puts("Error: not a catalog file");
        return 3;
    }
    if (h.version != CAT_VERSION) {
        printf("Error: unsupported version %u\n", h.version);
        return 3;
    }
    if (sum_bytes(fp, h.data_offset) != h.checksum) {
        puts("Error: checksum mismatch");
        return 3;
    }
    memcpy(title, h.title, 16);
    title[16] = '\0';
    printf("title   : %s\n", title);
    printf("version : %u\n", h.version);
    printf("records : %u\n", h.count);

    fseek(fp, h.data_offset, SEEK_SET);
    for (i = 0; i < h.count; i++) {
        if (fread(&r, sizeof(r), 1, fp) != 1) {
            printf("Error: truncated record %d\n", i + 1);
            return 3;
        }
        if (r.name_len == 0 || r.name_len > MAX_NAME) {
            printf("Error: bad name length in record %d\n", i + 1);
            return 3;
        }
        if (fread(name, 1, r.name_len, fp) != r.name_len) {
            printf("Error: truncated record %d\n", i + 1);
            return 3;
        }
        name[r.name_len] = '\0';
        print_record(i + 1, &r, name);
        if (!(r.flags & FLAG_SOLDOUT))
            total += (r.flags & FLAG_SALE) ? r.price / 10 * 9 : r.price;
    }
    printf("total   : %u\n", total);
    fclose(fp);
    return 0;
}
