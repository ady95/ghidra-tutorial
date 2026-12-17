/* ex09-library: 회원 포인트 적립 라이브러리 (24장 실습용, 책의 정답 헤더)
 *
 * 빌드 결과
 *   Linux   binaries/ex09-library/linux-x64/libpoint.so   (SONAME libpoint.so.2)
 *   Windows binaries/ex09-library/windows-x64/point.dll
 *
 * 모든 함수는 스레드 안전하지 않다. 예제의 회원 데이터는 모두 가상이다.
 */
#ifndef POINT_H
#define POINT_H

#include <stddef.h>

#ifdef _WIN32
#  define PT_API __declspec(dllexport)
#else
#  define PT_API __attribute__((visibility("default")))
#endif

/* 오류 코드: 모든 int 반환 함수는 실패하면 음수를 돌려준다 */
#define PT_OK            0
#define PT_ERR_ARG      -1   /* NULL 포인터, 형식이 틀린 회원 번호 */
#define PT_ERR_RANGE    -2   /* 등급, 금액, 포인트가 허용 범위 밖 */
#define PT_ERR_BALANCE  -3   /* 잔액 부족 */
#define PT_ERR_BUFFER   -4   /* 출력 버퍼가 작음 */
#define PT_ERR_HANDLE   -5   /* pt_open으로 만든 핸들이 아님 */

/* 회원 등급과 적립률(천분율) */
enum pt_tier {
    PT_BASIC  = 0,   /*  5 = 0.5% */
    PT_SILVER = 1,   /* 10 = 1%   */
    PT_GOLD   = 2,   /* 20 = 2%   */
    PT_VIP    = 3    /* 30 = 3%   */
};

#define PT_MAX_AMOUNT    10000000   /* 한 번에 적립할 수 있는 구매 금액(원) */
#define PT_MAX_EARN      50000      /* 한 번에 적립되는 최대 포인트 */
#define PT_MIN_REDEEM    100        /* 사용할 수 있는 최소 포인트, 10 단위 */

typedef struct pt_account pt_account;   /* 내부 구조는 공개하지 않는다 */

/* 라이브러리 버전 문자열 "2.3.1" */
PT_API const char *pt_version(void);

/* 계정 핸들을 만든다. member_id는 영문 대문자와 숫자 1~15자.
 * 실패하면 NULL (등급이 범위 밖이거나 회원 번호 형식이 틀림) */
PT_API pt_account *pt_open(int tier, const char *member_id);

/* 핸들을 닫는다. NULL이면 아무것도 하지 않는다. 닫은 핸들은 다시 쓰지 않는다 */
PT_API void pt_close(pt_account *acc);

/* 구매 금액(1~PT_MAX_AMOUNT원)에 등급 적립률을 곱해 포인트를 적립한다.
 * 적립 포인트 = 금액 × 적립률 / 1000 (버림), 최대 PT_MAX_EARN.
 * 성공하면 이번에 적립한 포인트, 실패하면 음수 오류 코드 */
PT_API int pt_earn(pt_account *acc, int amount);

/* 포인트를 사용한다. PT_MIN_REDEEM 이상, 10 단위.
 * 성공하면 남은 잔액, 실패하면 음수 오류 코드 */
PT_API int pt_redeem(pt_account *acc, int points);

/* 현재 잔액. 핸들이 잘못되면 음수 오류 코드 */
PT_API int pt_balance(const pt_account *acc);

/* "M1001 GOLD 12,340P" 형식 문자열을 buf에 쓴다.
 * buf가 NULL이면 필요한 길이(NUL 제외)만 돌려준다.
 * size가 길이 + 1보다 작으면 PT_ERR_BUFFER (size > 0이면 buf[0] = NUL).
 * 성공하면 쓴 길이(NUL 제외) */
PT_API int pt_format(const pt_account *acc, char *buf, size_t size);

/* 오류 코드의 설명 문자열. 모르는 코드는 "unknown error" */
PT_API const char *pt_strerror(int code);

#endif
