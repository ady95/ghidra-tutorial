#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* 매출 정산 프로그램 2.0 (25장): settle <결제금액(원)> <결제수단> [등급]
 * 1.0(settle.c, 21장)에서 바뀐 곳은 [변경]으로 표시했다.
 *
 *   결제수단: card | bank | point
 *   등급    : normal(생략 시) | silver | gold
 *
 * 업무 규칙 (원본 기준, 책의 정답)
 *   - 결제금액은 1원 이상 10,000,000원 이하의 정수
 *   - 할인율: 50,000원 이하 0%, 50,000원 초과 3%, 100,000원 이상 5%,
 *             300,000원 이상 7%                       [변경] 경계 포함 여부, 구간 추가
 *   - 등급 가산: silver +1%p, gold +2%p
 *       단, 할인 대상(기본 할인율 > 0)이고 포인트 결제가 아닐 때만
 *   - 할인 금액: 원 미만 버림, 최대 20,000원          [변경] 상한 10,000원 -> 20,000원
 *   - 수수료(할인 후 금액 기준)
 *       card  : 2.2%, 원 미만 반올림, 최소 100원     [변경] 2.5% -> 2.2%
 *       bank  : 건당 300원
 *       point : 0원
 *   - 정산액 = 결제금액 - 할인 금액 - 수수료, 10원 미만 버림  [변경] 절사 추가
 */

#define MIN_AMOUNT 1L
#define MAX_AMOUNT 10000000L
#define DISCOUNT_CAP 20000L
#define CARD_FEE_MIN 100L
#define BANK_FEE 300L

enum method { CARD, BANK, POINT };
enum grade { NORMAL, SILVER, GOLD };

static int parse_amount(const char *s, long *out)
{
    char *end;
    long v = strtol(s, &end, 10);

    if (end == s || *end != '\0')
        return -1;
    if (v < MIN_AMOUNT || v > MAX_AMOUNT)
        return -2;
    *out = v;
    return 0;
}

int discount_rate(long amount, int grade, int method)
{
    int rate = 0;

    if (amount > 50000)
        rate = 3;
    if (amount >= 100000)
        rate = 5;
    if (amount >= 300000)
        rate = 7;
    if (rate > 0 && method != POINT) {
        if (grade == SILVER)
            rate += 1;
        else if (grade == GOLD)
            rate += 2;
    }
    return rate;
}

long discount_amount(long amount, int rate)
{
    long d = amount * rate / 100;

    if (d > DISCOUNT_CAP)
        d = DISCOUNT_CAP;
    return d;
}

long settlement_fee(long pay, int method)
{
    long fee;

    switch (method) {
    case CARD:
        fee = (pay * 22 + 500) / 1000;
        if (fee < CARD_FEE_MIN)
            fee = CARD_FEE_MIN;
        return fee;
    case BANK:
        return BANK_FEE;
    default:
        return 0;
    }
}

long round_settle(long v)
{
    return v - v % 10;
}

int main(int argc, char *argv[])
{
    long amount, discount, pay, fee;
    int method, grade = NORMAL, rate;

    if (argc < 3 || argc > 4) {
        printf("Usage: %s <amount> <card|bank|point> [normal|silver|gold]\n", argv[0]);
        return 1;
    }
    switch (parse_amount(argv[1], &amount)) {
    case -1:
        puts("Error: invalid amount");
        return 1;
    case -2:
        puts("Error: amount out of range");
        return 1;
    }
    if (strcmp(argv[2], "card") == 0)
        method = CARD;
    else if (strcmp(argv[2], "bank") == 0)
        method = BANK;
    else if (strcmp(argv[2], "point") == 0)
        method = POINT;
    else {
        puts("Error: unknown payment method");
        return 1;
    }
    if (argc == 4) {
        if (strcmp(argv[3], "silver") == 0)
            grade = SILVER;
        else if (strcmp(argv[3], "gold") == 0)
            grade = GOLD;
        else if (strcmp(argv[3], "normal") != 0) {
            puts("Error: unknown grade");
            return 1;
        }
    }
    rate = discount_rate(amount, grade, method);
    discount = discount_amount(amount, rate);
    pay = amount - discount;
    fee = settlement_fee(pay, method);
    printf("amount   : %ld\n", amount);
    printf("rate     : %d%%\n", rate);
    printf("discount : %ld\n", discount);
    printf("pay      : %ld\n", pay);
    printf("fee      : %ld\n", fee);
    printf("settle   : %ld\n", round_settle(pay - fee));
    return 0;
}
