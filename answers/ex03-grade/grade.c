#include <stdio.h>
#include <stdlib.h>

/* 성적 등급 계산기: grade <점수1> [점수2 ...]
 * 점수마다 등급을 출력하고 마지막에 평균과 평균 등급을 출력한다.
 */

char to_grade(int score)
{
    if (score >= 90) return 'A';
    if (score >= 80) return 'B';
    if (score >= 70) return 'C';
    if (score >= 60) return 'D';
    return 'F';
}

int main(int argc, char *argv[])
{
    int i, score, count = 0, total = 0, average;

    if (argc < 2) {
        printf("Usage: %s <score> [score ...]\n", argv[0]);
        return 1;
    }
    for (i = 1; i < argc; i++) {
        score = atoi(argv[i]);
        if (score < 0 || score > 100) {
            printf("skip: %d (out of range)\n", score);
            continue;
        }
        printf("score %3d -> %c\n", score, to_grade(score));
        total += score;
        count++;
    }
    if (count == 0) {
        puts("no valid scores");
        return 1;
    }
    average = total / count;
    printf("average %d -> %c\n", average, to_grade(average));
    return 0;
}
