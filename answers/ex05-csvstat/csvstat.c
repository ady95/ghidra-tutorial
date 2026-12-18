/*
 * csvstat — 5단계 실습 예제: CSV 통계 프로그램 (반복문과 배열)
 *
 * 사용: csvstat <파일.csv>
 *   첫 줄은 열 이름. 열마다 모든 값이 정수이면 숫자 열로 보고
 *   개수, 합계, 최솟값, 최댓값, 평균(소수 첫째 자리, 반올림), 중앙값을 출력한다.
 *   정수가 아닌 값이 하나라도 있으면 text 열로 표시한다.
 *   열 개수가 머리글과 다른 줄은 건너뛰고 개수를 센다.
 *
 * 종료 코드: 0 정상, 1 파일 열기 실패·사용법 오류, 2 머리글 없음
 * 모든 데이터는 가상이다.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_COLS 8
#define MAX_ROWS 500
#define MAX_LINE 256
#define NAME_LEN 16

static char names[MAX_COLS][NAME_LEN];
static long values[MAX_COLS][MAX_ROWS];
static int is_text[MAX_COLS];
static int ncols, nrows, skipped;

/* 줄 끝의 \r\n을 지우고, 쉼표로 나눠 fields에 넣는다. 필드 수를 돌려준다. */
static int split(char *line, char *fields[], int max)
{
    int n = 0;
    line[strcspn(line, "\r\n")] = '\0';
    char *p = line;
    while (n < max) {
        fields[n++] = p;
        char *c = strchr(p, ',');
        if (!c)
            break;
        *c = '\0';
        p = c + 1;
    }
    return n;
}

static int parse_long(const char *s, long *out)
{
    char *end;
    if (*s == '\0')
        return 0;
    long v = strtol(s, &end, 10);
    if (*end != '\0')
        return 0;
    *out = v;
    return 1;
}

/* 삽입 정렬 */
static void sort_values(long *a, int n)
{
    for (int i = 1; i < n; i++) {
        long key = a[i];
        int j = i - 1;
        while (j >= 0 && a[j] > key) {
            a[j + 1] = a[j];
            j--;
        }
        a[j + 1] = key;
    }
}

/* 10배 한 값을 "정수.소수" 문자열로 (부호 포함) */
static void fmt10(char *buf, long v10)
{
    long a = labs(v10);
    sprintf(buf, "%s%ld.%ld", v10 < 0 ? "-" : "", a / 10, a % 10);
}

static void print_column(int c)
{
    if (is_text[c] || nrows == 0) {
        printf("%-10s %6s\n", names[c], "text");
        return;
    }
    long sum = 0, min = values[c][0], max = values[c][0];
    for (int r = 0; r < nrows; r++) {
        long v = values[c][r];
        sum += v;
        if (v < min)
            min = v;
        if (v > max)
            max = v;
    }
    /* 평균 ×10을 반올림 (음수도 0에서 먼 쪽으로) */
    long t = sum * 10;
    long mean10 = t >= 0 ? (t + nrows / 2) / nrows : -((-t + nrows / 2) / nrows);
    long sorted[MAX_ROWS];
    memcpy(sorted, values[c], sizeof(long) * nrows);
    sort_values(sorted, nrows);
    long med10 = nrows % 2 ? sorted[nrows / 2] * 10
                           : (sorted[nrows / 2 - 1] + sorted[nrows / 2]) * 10 / 2;
    char mean[24], med[24];
    fmt10(mean, mean10);
    fmt10(med, med10);
    printf("%-10s %6d %10ld %8ld %8ld %8s %8s\n", names[c], nrows, sum, min, max, mean, med);
}

int main(int argc, char *argv[])
{
    if (argc != 2) {
        fprintf(stderr, "usage: csvstat <file.csv>\n");
        return 1;
    }
    FILE *fp = fopen(argv[1], "r");
    if (!fp) {
        fprintf(stderr, "cannot open %s\n", argv[1]);
        return 1;
    }
    char line[MAX_LINE];
    char *fields[MAX_COLS];
    if (!fgets(line, sizeof line, fp)) {
        fprintf(stderr, "no header\n");
        fclose(fp);
        return 2;
    }
    ncols = split(line, fields, MAX_COLS);
    for (int c = 0; c < ncols; c++) {
        strncpy(names[c], fields[c], NAME_LEN - 1);
        names[c][NAME_LEN - 1] = '\0';
    }
    while (fgets(line, sizeof line, fp)) {
        if (line[0] == '\n' || line[0] == '\r')
            continue;
        if (split(line, fields, MAX_COLS) != ncols || nrows >= MAX_ROWS) {
            skipped++;
            continue;
        }
        for (int c = 0; c < ncols; c++) {
            long v;
            if (parse_long(fields[c], &v))
                values[c][nrows] = v;
            else
                is_text[c] = 1;
        }
        nrows++;
    }
    fclose(fp);

    printf("rows %d  columns %d  skipped %d\n", nrows, ncols, skipped);
    printf("%-10s %6s %10s %8s %8s %8s %8s\n", "column", "count", "sum", "min", "max", "mean", "median");
    for (int c = 0; c < ncols; c++)
        print_column(c);
    return 0;
}
