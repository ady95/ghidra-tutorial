#include <stdio.h>

static const char *APP_VERSION = "1.0.3";

void print_greeting(const char *name)
{
    printf("Hello, %s!\n", name);
}

int main(int argc, char *argv[])
{
    const char *name = "Ghidra";

    if (argc > 1) {
        name = argv[1];
    }
    print_greeting(name);
    printf("hello version %s\n", APP_VERSION);
    return 0;
}
