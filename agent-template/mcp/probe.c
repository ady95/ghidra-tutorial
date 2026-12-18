#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <errno.h>
/* 격리 확인용: 네트워크 접속, 파일 쓰기, 시간 끌기를 시도한다 */
int main(int argc, char **argv) {
    if (argc > 1 && strcmp(argv[1], "net") == 0) {
        int s = socket(AF_INET, SOCK_STREAM, 0);
        struct sockaddr_in a = {0};
        a.sin_family = AF_INET; a.sin_port = htons(80);
        inet_pton(AF_INET, "1.1.1.1", &a.sin_addr);
        if (connect(s, (struct sockaddr *)&a, sizeof a) == 0) puts("net: connected");
        else printf("net: %s\n", strerror(errno));
        return 0;
    }
    if (argc > 2 && strcmp(argv[1], "write") == 0) {
        FILE *f = fopen(argv[2], "w");
        if (f) { fputs("x\n", f); fclose(f); printf("write %s: ok\n", argv[2]); }
        else printf("write %s: %s\n", argv[2], strerror(errno));
        return 0;
    }
    if (argc > 1 && strcmp(argv[1], "sleep") == 0) { sleep(30); puts("woke"); return 0; }
    char cwd[256]; getcwd(cwd, sizeof cwd);
    printf("argv0=%s cwd=%s\n", argv[0], cwd);
    return 0;
}
