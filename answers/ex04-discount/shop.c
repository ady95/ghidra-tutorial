#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* 상품 할인 계산기: shop <구매금액(원)> [member]
 *
 * 업무 규칙 (원본 기준, 책의 정답)
 *   - 50,000원 이상          : 5% 할인
 *   - 100,000원 초과         : 10% 할인   (정확히 100,000원은 5%)
 *   - 회원(member)이고 할인 대상이면 할인율 +2%p
 *   - 할인 금액은 원 단위 미만 버림 (정수 나눗셈)
 */

int discount_rate(long amount, int is_member)
{
    int rate = 0;

    if (amount >= 50000) {
        rate = 5;
    }
    if (amount > 100000) {
        rate = 10;
    }
    if (is_member && rate > 0) {
        rate += 2;
    }
    return rate;
}

long discount_amount(long amount, int rate)
{
    return amount * rate / 100;
}

int main(int argc, char *argv[])
{
    long amount, discount;
    int is_member = 0, rate;

    if (argc < 2) {
        printf("Usage: %s <amount> [member]\n", argv[0]);
        return 1;
    }
    amount = atol(argv[1]);
    if (amount < 0) {
        puts("Error: negative amount");
        return 1;
    }
    if (argc > 2 && strcmp(argv[2], "member") == 0) {
        is_member = 1;
    }
    rate = discount_rate(amount, is_member);
    discount = discount_amount(amount, rate);
    printf("amount   : %ld\n", amount);
    printf("rate     : %d%%\n", rate);
    printf("discount : %ld\n", discount);
    printf("pay      : %ld\n", amount - discount);
    return 0;
}
