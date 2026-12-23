/* Use BlueZ's heart rate server with the connected socket on stdin. */
#define main original_main
#include "tools/btgatt-server.c"
#undef main

int main(void)
{
    mainloop_init();
    if (!server_create(0, 23, true))
        return 1;
    return mainloop_run();
}
