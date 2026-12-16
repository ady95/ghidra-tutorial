#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* 고객 정보 관리 프로그램 (교육용. 고객 데이터는 모두 가상)
 * 표준 입력으로 명령을 받는다: list | add <이름> <포인트> | find <이름> | quit
 * 고객 정보는 힙에 연결 리스트로 저장되며 프로그램이 끝나면 사라진다.
 */

#define NAME_LEN 16
#define MAX_CUSTOMERS 8

struct customer {
    int id;
    char name[NAME_LEN];
    int points;
    char level;
    struct customer *next;
};

static const char *SHOP_NAME = "Ghidra Mart";
static int next_id = 1001;
int customer_count;
struct customer *head;

char level_of(int points)
{
    if (points >= 5000) return 'G';
    if (points >= 1000) return 'S';
    return 'B';
}

struct customer *add_customer(const char *name, int points)
{
    struct customer *c;

    if (customer_count >= MAX_CUSTOMERS)
        return NULL;
    c = malloc(sizeof(struct customer));
    if (c == NULL)
        return NULL;
    c->id = next_id++;
    strncpy(c->name, name, NAME_LEN - 1);
    c->name[NAME_LEN - 1] = '\0';
    c->points = points;
    c->level = level_of(points);
    c->next = head;
    head = c;
    customer_count++;
    return c;
}

struct customer *find_customer(const char *name)
{
    struct customer *c;

    for (c = head; c != NULL; c = c->next)
        if (strcmp(c->name, name) == 0)
            return c;
    return NULL;
}

void print_customer(const struct customer *c)
{
    printf("%d %-15s %6d %c\n", c->id, c->name, c->points, c->level);
}

void free_all(void)
{
    struct customer *c = head, *next;

    while (c != NULL) {
        next = c->next;
        free(c);
        c = next;
    }
    head = NULL;
    customer_count = 0;
}

int main(void)
{
    char line[64];
    char name[32];
    int points;
    struct customer *c;

    add_customer("HongGildong", 7200);
    add_customer("KimCheolsu", 1500);
    add_customer("LeeYounghee", 300);

    printf("%s customer manager\n", SHOP_NAME);
    for (;;) {
        printf("> ");
        fflush(stdout);
        if (fgets(line, sizeof(line), stdin) == NULL)
            break;
        if (strncmp(line, "quit", 4) == 0)
            break;
        if (strncmp(line, "list", 4) == 0) {
            printf("%d customers\n", customer_count);
            for (c = head; c != NULL; c = c->next)
                print_customer(c);
        } else if (sscanf(line, "add %31s %d", name, &points) == 2) {
            c = add_customer(name, points);
            if (c == NULL)
                puts("cannot add: list is full");
            else
                print_customer(c);
        } else if (sscanf(line, "find %31s", name) == 1) {
            c = find_customer(name);
            if (c == NULL)
                printf("not found: %s\n", name);
            else
                print_customer(c);
        } else {
            puts("commands: list | add <name> <points> | find <name> | quit");
        }
    }
    free_all();
    return 0;
}
