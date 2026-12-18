#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* 매장 일 마감 프로그램 (30장): daily <판매기록 파일> [--sync]
 *
 * 판매기록 한 줄: <종류> <상품코드> <수량> <단가>
 *   N 일반 상품 : 금액 = 수량 × 단가
 *   W 무게 상품 : 수량은 g, 단가는 kg당 가격. 금액 = 수량 × 단가 / 1000 (원 미만 반올림)
 *   R 반품      : 금액 = -(수량 × 단가)
 *   C 쿠폰      : 금액 = -단가 (수량은 쓰지 않음)
 *   P 봉투      : 금액 = 수량 × 100 (단가는 쓰지 않음)
 *   V 직전 취소 : 같은 영수증의 바로 앞 줄을 없앰 (상품코드·수량·단가는 쓰지 않음)
 * 빈 줄이나 '#'로 시작하는 줄에서 영수증 하나가 끝난다.
 *
 * 출력 (원 단위 정수)
 *   lines    : 남은 판매 줄 수
 *   receipts : 판매 줄이 하나 이상 있는 영수증 수
 *   total    : 금액 합계
 *   supply   : 공급가액 = total × 10 / 11 (버림)
 *   vat      : 부가세 = total - supply
 *   avg      : 영수증당 평균 = total / receipts (원 미만 반올림, 영수증이 없으면 0)
 *   max      : 금액이 가장 큰 줄의 금액과 상품코드
 *
 * --sync: 이 빌드에는 전송 기능이 없다. 환경 변수 DAILY_SYNC_TOKEN이 있으면
 *         보낼 요청을 화면에 보여 주기만 하고, 없으면 안내 문구를 출력한다.
 */

#define MAX_LINES 1000
#define BAG_PRICE 100

struct sale {
    char kind;
    char code[7];
    int qty;
    int price;
    long amount;
};

static struct sale sales[MAX_LINES];
static int nsales;

long line_amount(const struct sale *s)
{
    switch (s->kind) {
    case 'N':
        return (long)s->qty * s->price;
    case 'W':
        return ((long)s->qty * s->price + 500) / 1000;
    case 'R':
        return -(long)s->qty * s->price;
    case 'C':
        return -(long)s->price;
    case 'P':
        return (long)s->qty * BAG_PRICE;
    default:
        return 0;
    }
}

long sum_amounts(const struct sale *s, int n)
{
    long t = 0;
    for (int i = 0; i < n; i++)
        t += s[i].amount;
    return t;
}

long average(long total, int count)
{
    if (count == 0)
        return 0;
    return (total + count / 2) / count;
}

/* 디버그용. 이 프로그램 어디에서도 부르지 않는다. */
void dump_sales(FILE *out)
{
    for (int i = 0; i < nsales; i++)
        fprintf(out, "DEBUG %c %s qty=%d price=%d amount=%ld\n",
                sales[i].kind, sales[i].code, sales[i].qty, sales[i].price, sales[i].amount);
}

static void sync_report(long total, int lines)
{
    const char *token = getenv("DAILY_SYNC_TOKEN");

    if (token == NULL) {
        puts("sync: DAILY_SYNC_TOKEN not set, skipped");
        return;
    }
    printf("sync: POST https://pos.example.com/api/v1/close\n");
    printf("sync: Authorization: Bearer %.4s...\n", token);
    printf("sync: {\"lines\":%d,\"total\":%ld}\n", lines, total);
    puts("sync: transport not built in, nothing sent");
}

int main(int argc, char *argv[])
{
    FILE *f;
    char buf[256];
    int receipts = 0, in_receipt = 0, receipt_start = 0;
    int sync = 0;

    if (argc < 2 || argc > 3) {
        fprintf(stderr, "Usage: %s <sales file> [--sync]\n", argv[0]);
        return 1;
    }
    if (argc == 3) {
        if (strcmp(argv[2], "--sync") != 0) {
            fprintf(stderr, "Error: unknown option %s\n", argv[2]);
            return 1;
        }
        sync = 1;
    }
    f = fopen(argv[1], "r");
    if (f == NULL) {
        fprintf(stderr, "Error: cannot open %s\n", argv[1]);
        return 2;
    }
    while (fgets(buf, sizeof buf, f) != NULL) {
        struct sale s;
        char kind;

        if (buf[0] == '\n' || buf[0] == '#') {
            if (in_receipt && nsales > receipt_start)
                receipts++;
            in_receipt = 0;
            receipt_start = nsales;
            continue;
        }
        in_receipt = 1;
        memset(&s, 0, sizeof s);
        if (sscanf(buf, " %c %6s %d %d", &kind, s.code, &s.qty, &s.price) < 1)
            continue;
        if (kind == 'V') {
            if (nsales > receipt_start)
                nsales--;
            continue;
        }
        if (nsales >= MAX_LINES) {
            fprintf(stderr, "Error: too many lines\n");
            fclose(f);
            return 3;
        }
        s.kind = kind;
        s.amount = line_amount(&s);
        sales[nsales++] = s;
    }
    fclose(f);
    if (in_receipt && nsales > receipt_start)
        receipts++;

    long total = sum_amounts(sales, nsales);
    long supply = total * 10 / 11;
    int best = -1;
    for (int i = 0; i < nsales; i++)
        if (best < 0 || sales[i].amount > sales[best].amount)
            best = i;

    printf("lines    : %d\n", nsales);
    printf("receipts : %d\n", receipts);
    printf("total    : %ld\n", total);
    printf("supply   : %ld\n", supply);
    printf("vat      : %ld\n", total - supply);
    printf("avg      : %ld\n", average(total, receipts));
    if (best >= 0)
        printf("max      : %ld (%s)\n", sales[best].amount, sales[best].code);
    if (sync)
        sync_report(total, nsales);
    return 0;
}
