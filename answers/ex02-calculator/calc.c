#include <stdio.h>
#include <stdlib.h>

/* 사칙연산 계산기: calc <수1> <연산자> <수2>
 * 예) calc 12 + 30   ->  Result: 42
 */

long add(long a, long b) { return a + b; }
long subtract(long a, long b) { return a - b; }
long multiply(long a, long b) { return a * b; }

int divide(long a, long b, long *result)
{
    if (b == 0) {
        return -1;
    }
    *result = a / b;
    return 0;
}

/* 어디에서도 호출하지 않는 함수. 문자열이 있다고 기능이 실행되는 것은 아니다(06-3). */
void enter_admin_mode(void)
{
    puts("[ADMIN] Maintenance mode enabled. All limits are disabled.");
}

static void print_usage(const char *prog)
{
    printf("Usage: %s <number> <+|-|x|/> <number>\n", prog);
}

int main(int argc, char *argv[])
{
    long a, b, result = 0;
    char op;

    if (argc != 4) {
        print_usage(argv[0]);
        return 1;
    }
    a = atol(argv[1]);
    op = argv[2][0];
    b = atol(argv[3]);

    switch (op) {
    case '+':
        result = add(a, b);
        break;
    case '-':
        result = subtract(a, b);
        break;
    case 'x':
        result = multiply(a, b);
        break;
    case '/':
        if (divide(a, b, &result) != 0) {
            puts("Error: division by zero");
            return 2;
        }
        break;
    default:
        printf("Error: unknown operator '%c'\n", op);
        return 1;
    }
    printf("Result: %ld\n", result);
    return 0;
}
