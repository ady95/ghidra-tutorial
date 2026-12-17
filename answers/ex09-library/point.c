/* ex09-library: 회원 포인트 적립 라이브러리 구현 (24장 실습용)
 * 공개 함수는 point.h의 PT_API 함수 8개뿐이고, 나머지는 static 내부 함수다.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "point.h"

#define PT_MAGIC 0x50544143u   /* 메모리에서 "CATP"로 보이는 표식 */

struct pt_account {
    unsigned int magic;      /* 살아 있는 핸들이면 PT_MAGIC */
    int tier;
    int balance;
    int earned_total;        /* 지금까지 적립한 포인트 합계 (사용해도 줄지 않음) */
    char member_id[16];
};

static const int tier_rate[4] = { 5, 10, 20, 30 };
static const char *const tier_name[4] = { "BASIC", "SILVER", "GOLD", "VIP" };

static const char *const error_text[6] = {
    "ok",
    "invalid argument",
    "out of range",
    "insufficient balance",
    "buffer too small",
    "invalid handle",
};

static int check_handle(const pt_account *acc)
{
    if (acc == NULL)
        return PT_ERR_ARG;
    if (acc->magic != PT_MAGIC)
        return PT_ERR_HANDLE;
    return PT_OK;
}

static int valid_member_id(const char *id)
{
    size_t i, n;

    if (id == NULL)
        return 0;
    n = strlen(id);
    if (n < 1 || n > 15)
        return 0;
    for (i = 0; i < n; i++) {
        if (!((id[i] >= 'A' && id[i] <= 'Z') || (id[i] >= '0' && id[i] <= '9')))
            return 0;
    }
    return 1;
}

/* 12340 -> "12,340" */
static void put_commas(char *out, int value)
{
    char digits[16];
    int n, i, j = 0;

    n = snprintf(digits, sizeof digits, "%d", value);
    for (i = 0; i < n; i++) {
        if (i > 0 && (n - i) % 3 == 0)
            out[j++] = ',';
        out[j++] = digits[i];
    }
    out[j] = '\0';
}

PT_API const char *pt_version(void)
{
    return "2.3.1";
}

PT_API pt_account *pt_open(int tier, const char *member_id)
{
    pt_account *acc;

    if (tier < PT_BASIC || tier > PT_VIP || !valid_member_id(member_id))
        return NULL;
    acc = calloc(1, sizeof *acc);
    if (acc == NULL)
        return NULL;
    acc->magic = PT_MAGIC;
    acc->tier = tier;
    strcpy(acc->member_id, member_id);
    return acc;
}

PT_API void pt_close(pt_account *acc)
{
    if (acc == NULL)
        return;
    acc->magic = 0;
    free(acc);
}

PT_API int pt_earn(pt_account *acc, int amount)
{
    int rc = check_handle(acc);
    long long points;

    if (rc != PT_OK)
        return rc;
    if (amount < 1 || amount > PT_MAX_AMOUNT)
        return PT_ERR_RANGE;
    points = (long long)amount * tier_rate[acc->tier] / 1000;
    if (points > PT_MAX_EARN)
        points = PT_MAX_EARN;
    acc->balance += (int)points;
    acc->earned_total += (int)points;
    return (int)points;
}

PT_API int pt_redeem(pt_account *acc, int points)
{
    int rc = check_handle(acc);

    if (rc != PT_OK)
        return rc;
    if (points < PT_MIN_REDEEM || points % 10 != 0)
        return PT_ERR_RANGE;
    if (points > acc->balance)
        return PT_ERR_BALANCE;
    acc->balance -= points;
    return acc->balance;
}

PT_API int pt_balance(const pt_account *acc)
{
    int rc = check_handle(acc);

    if (rc != PT_OK)
        return rc;
    return acc->balance;
}

PT_API int pt_format(const pt_account *acc, char *buf, size_t size)
{
    char text[64];
    char amount[24];
    int rc = check_handle(acc);
    int len;

    if (rc != PT_OK)
        return rc;
    put_commas(amount, acc->balance);
    len = snprintf(text, sizeof text, "%s %s %sP",
                   acc->member_id, tier_name[acc->tier], amount);
    if (buf == NULL)
        return len;
    if (size < (size_t)len + 1) {
        if (size > 0)
            buf[0] = '\0';
        return PT_ERR_BUFFER;
    }
    memcpy(buf, text, (size_t)len + 1);
    return len;
}

PT_API const char *pt_strerror(int code)
{
    if (code > 0 || code < PT_ERR_HANDLE)
        return "unknown error";
    return error_text[-code];
}
