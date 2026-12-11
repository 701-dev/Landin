/* A debugger's session for refine-dap: one long-lived program spoken to
   over pipes on its standard input and output, its standard error left
   as refine-dap's own, and, when asked, two more pipes whose write ends
   the debugger holds as descriptors 3 and 4 for the program it debugs to
   write its output to (GDB starts that program through a shell, whose
   redirections name them).  Waiting polls the editor's standard input
   beside the session's read ends, so one thread serves both, unless the
   caller waits for the debugger alone: then the editor's bytes do not
   end the wait (V3-02).

   Every descriptor refine-dap keeps is close-on-exec, and SIGPIPE is
   ignored while a session is open: a debugger that has ended makes a
   write fail with EPIPE, which the adapter reports, rather than ending
   refine-dap.  Nothing here reads a file or reaches a target fact.

   When asked to go through a relay, the program started is one that
   stands between refine-dap and the debugger (D5679): it reads a token
   line on its standard input, answers with a loopback TCP port on its
   standard output, accepts one connection there, no more, and relays
   only a connection whose first line is the token.  The session's input
   and output are then that connection's two ends, and the relay's
   standard streams are closed.  LLVM's lldb-dap.exe, run from WSL,
   deadlocks on standard streams WSL gives it, a read pending on one
   holding a write on the other, in about half of all sessions (D2351),
   and its own listener takes any local process's connection: the relay
   gives it pipes of Windows' own instead. */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <spawn.h>
#include <stdlib.h>
#include <string.h>
#include <arpa/inet.h>
#include <netinet/in.h>
#include <stdio.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

extern char **environ;

enum { LANDIN_DEBUGGER_ABOVE = 10 };

/* What landin_debugger_start returns when a relay failed: negative, so
   no errno is one (V3-21). */
enum { LANDIN_DEBUGGER_NO_PORT = -1, LANDIN_DEBUGGER_REFUSED = -2 };

/* 127.0.0.1, which Darwin's headers name INADDR_LOOPBACK only outside
   strict POSIX. */
#define LANDIN_DEBUGGER_LOOPBACK 0x7f000001UL

int landin_debugger_start(char *const args[], char *const settings[],
                          int pipes, int own_group, int through_relay,
                          int *child, int descriptors[4]);
int landin_debugger_wait(const int descriptors[4], int milliseconds,
                         int watch_input, int ready[5]);
long landin_debugger_read(int descriptor, char *into, long length);
int landin_debugger_write(int descriptor, const char *item, long length);
int landin_debugger_stop(int child, int descriptors[4], int milliseconds,
                         int *status);

/* DESCRIPTOR moved above every number a child is given, close-on-exec;
   -1 when the host refuses. */
static int landin_debugger_lift(int descriptor)
{
    int lifted = fcntl(descriptor, F_DUPFD_CLOEXEC, LANDIN_DEBUGGER_ABOVE);
    int saved = errno;
    close(descriptor);
    errno = saved;
    return lifted;
}

static int landin_debugger_pipe(int ends[2])
{
    int made[2];
    if (pipe(made) != 0)
        return -1;
    ends[0] = landin_debugger_lift(made[0]);
    ends[1] = landin_debugger_lift(made[1]);
    if (ends[0] < 0 || ends[1] < 0) {
        if (ends[0] >= 0) close(ends[0]);
        if (ends[1] >= 0) close(ends[1]);
        return -1;
    }
    return 0;
}

/* Whether ENTRY, NAME=VALUE, sets the variable SETTING sets. */
static int landin_debugger_same_name(const char *entry, const char *setting)
{
    const char *equals = strchr(setting, '=');
    size_t length = equals ? (size_t)(equals - setting) : strlen(setting);
    return strncmp(entry, setting, length) == 0 && entry[length] == '=';
}

/* TOKEN, 64 hexadecimal digits of 32 random bytes and a line feed; 0,
   or an errno. */
static int landin_debugger_token(char token[66])
{
    static const char digits[] = "0123456789abcdef";
    unsigned char bytes[32];
    size_t got = 0, index;
    int source = open("/dev/urandom", O_RDONLY | O_CLOEXEC);
    if (source < 0)
        return errno != 0 ? errno : EIO;
    while (got < sizeof bytes) {
        ssize_t read_now = read(source, bytes + got, sizeof bytes - got);
        if (read_now < 0 && errno == EINTR)
            continue;
        if (read_now <= 0) {
            close(source);
            return EIO;
        }
        got += (size_t)read_now;
    }
    close(source);
    for (index = 0; index < sizeof bytes; index++) {
        token[2 * index] = digits[bytes[index] >> 4];
        token[2 * index + 1] = digits[bytes[index] & 15];
    }
    token[64] = '\n';
    token[65] = '\0';
    return 0;
}

/* The port the relay names on DESCRIPTOR, one line of decimal digits,
   read within 20 s; 0 when none came, at once when the relay ended. */
static int landin_debugger_relay_port(int descriptor)
{
    char line[16];
    size_t length = 0;
    long port = 0;
    struct timespec start, now;
    clock_gettime(CLOCK_MONOTONIC, &start);
    for (;;) {
        struct pollfd watched;
        long left;
        ssize_t got;
        clock_gettime(CLOCK_MONOTONIC, &now);
        left = 20000 - ((now.tv_sec - start.tv_sec) * 1000
                        + (now.tv_nsec - start.tv_nsec) / 1000000);
        if (left <= 0)
            return 0;
        watched.fd = descriptor;
        watched.events = POLLIN;
        watched.revents = 0;
        if (poll(&watched, 1, (int)left) < 0) {
            if (errno == EINTR)
                continue;
            return 0;
        }
        if (watched.revents == 0)
            continue;
        got = read(descriptor, line + length, 1);
        if (got < 0 && errno == EINTR)
            continue;
        if (got <= 0)
            return 0;
        if (line[length] == '\r')
            continue;
        if (line[length] == '\n')
            break;
        if (line[length] < '0' || line[length] > '9'
            || ++length == sizeof line)
            return 0;
    }
    if (length == 0)
        return 0;
    line[length] = '\0';
    port = strtol(line, NULL, 10);
    return port > 0 && port < 65536 ? (int)port : 0;
}

/* NAME as the search path finds it, in FOUND, which holds SIZE bytes: a
   name with a slash is itself, and one without is looked for in each
   element of PATH.  An empty element, or an unset PATH, is no directory,
   as refine's own tool lookup reads them, where posix_spawnp would take
   the working directory (V3-18).  0, or an errno. */
static int landin_debugger_find(const char *name, char *found, size_t size)
{
    const char *search = getenv("PATH"), *element;
    size_t length = strlen(name);

    if (strchr(name, '/') != NULL) {
        if (length + 1 > size)
            return ENAMETOOLONG;
        memcpy(found, name, length + 1);
        return 0;
    }
    if (search == NULL || length == 0)
        return ENOENT;
    for (element = search; ; ) {
        const char *end = strchr(element, ':');
        size_t directory = end ? (size_t)(end - element) : strlen(element);
        if (directory > 0 && directory + 1 + length + 1 <= size) {
            memcpy(found, element, directory);
            found[directory] = '/';
            memcpy(found + directory + 1, name, length + 1);
            if (access(found, X_OK) == 0) {
                struct stat item;
                if (stat(found, &item) == 0 && S_ISREG(item.st_mode))
                    return 0;
            }
        }
        if (end == NULL)
            break;
        element = end + 1;
    }
    return ENOENT;
}

/* A connection to PORT on the loopback address that has said TOKEN; -1
   when none was made. */
static int landin_debugger_connect(int port, const char *token)
{
    struct sockaddr_in address;
    int made = socket(AF_INET, SOCK_STREAM, 0);
    if (made < 0)
        return -1;
    memset(&address, 0, sizeof address);
    address.sin_family = AF_INET;
    address.sin_addr.s_addr = htonl(LANDIN_DEBUGGER_LOOPBACK);
    address.sin_port = htons((unsigned short)port);
    if (connect(made, (struct sockaddr *)&address, sizeof address) != 0
        || landin_debugger_write(made, token, (long)strlen(token)) != 0) {
        close(made);
        return -1;
    }
    return landin_debugger_lift(made);
}

/* Start ARGS[0], found as landin_debugger_find finds it, with ARGS, in
   this process's environment with each NAME=VALUE of SETTINGS in place
   of the inherited one, in a process group of its own when OWN_GROUP.
   DESCRIPTORS receives the write end of its standard input, the read end
   of its standard output and, when PIPES, the read ends of the pipes it
   holds as 3 and 4; else -1.  When THROUGH_RELAY,
   ARGS[0] is a relay as above, and the first two are the connection's
   ends instead.  0, an errno, or LANDIN_DEBUGGER_NO_PORT when the relay
   ended, or named no port, before the connection was made, or
   LANDIN_DEBUGGER_REFUSED when it refused the connection. */
int landin_debugger_start(char *const args[], char *const settings[],
                          int pipes, int own_group, int through_relay,
                          int *child, int descriptors[4])
{
    char token[66];
    char program_path[4096];
    int input[2] = {-1, -1}, output[2] = {-1, -1};
    int program[2] = {-1, -1}, errors[2] = {-1, -1};
    posix_spawn_file_actions_t actions;
    posix_spawnattr_t attributes;
    sigset_t defaults;
    size_t inherited = 0, given = 0, count = 0, index, other;
    char **environment;
    pid_t pid;
    int error = 0;

    *child = 0;
    descriptors[0] = descriptors[1] = descriptors[2] = descriptors[3] = -1;
    signal(SIGPIPE, SIG_IGN);
    while (environ[inherited] != NULL) inherited++;
    while (settings[given] != NULL) given++;
    environment = calloc(inherited + given + 1, sizeof *environment);
    if (environment == NULL)
        return ENOMEM;
    for (index = 0; index < inherited; index++) {
        int replaced = 0;
        for (other = 0; other < given; other++)
            if (landin_debugger_same_name(environ[index], settings[other]))
                replaced = 1;
        if (!replaced)
            environment[count++] = environ[index];
    }
    for (other = 0; other < given; other++)
        environment[count++] = settings[other];
    environment[count] = NULL;

    error = landin_debugger_find(args[0], program_path, sizeof program_path);
    if (error != 0)
        goto failed;
    if (through_relay) {
        error = landin_debugger_token(token);
        if (error != 0)
            goto failed;
    }
    if (landin_debugger_pipe(input) != 0
        || landin_debugger_pipe(output) != 0
        || (pipes && (landin_debugger_pipe(program) != 0
                      || landin_debugger_pipe(errors) != 0))) {
        error = errno != 0 ? errno : EMFILE;
        goto failed;
    }
    error = posix_spawn_file_actions_init(&actions);
    if (error != 0)
        goto failed;
    error = posix_spawnattr_init(&attributes);
    if (error != 0) {
        posix_spawn_file_actions_destroy(&actions);
        goto failed;
    }
    sigemptyset(&defaults);
    sigaddset(&defaults, SIGPIPE);
    sigaddset(&defaults, SIGINT);
    error = posix_spawnattr_setsigdefault(&attributes, &defaults);
    /* Its own process group when OWN_GROUP: a signal meant for
       refine-dap's group, an editor's interrupt among them, is not the
       debugger's.  A Windows program WSL starts in a group of its own
       stalls (D2292), so a Windows debugger shares refine-dap's. */
    if (error == 0 && own_group)
        error = posix_spawnattr_setpgroup(&attributes, 0);
    if (error == 0)
        error = posix_spawnattr_setflags
            (&attributes, POSIX_SPAWN_SETSIGDEF
                          | (own_group ? POSIX_SPAWN_SETPGROUP : 0));
    if (error == 0)
        error = posix_spawn_file_actions_adddup2(&actions, input[0], 0);
    if (error == 0)
        error = posix_spawn_file_actions_adddup2(&actions, output[1], 1);
    if (error == 0 && pipes)
        error = posix_spawn_file_actions_adddup2(&actions, program[1], 3);
    if (error == 0 && pipes)
        error = posix_spawn_file_actions_adddup2(&actions, errors[1], 4);
    if (error == 0)
        error = posix_spawn(&pid, program_path, &actions, &attributes,
                            args, environment);
    posix_spawn_file_actions_destroy(&actions);
    posix_spawnattr_destroy(&attributes);
    if (error != 0)
        goto failed;
    free(environment);
    close(input[0]);
    close(output[1]);
    if (pipes) {
        close(program[1]);
        close(errors[1]);
    }
    *child = (int)pid;
    if (through_relay) {
        /* The token to the relay, its port back, and a connection that
           says the token: anything else ends the relay, as a session
           that fails to start leaves nothing running. */
        int port = landin_debugger_write(input[1], token, 65) == 0
            ? landin_debugger_relay_port(output[0]) : 0;
        int connection = port == 0 ? -1
            : landin_debugger_connect(port, token);
        int joined = connection < 0 ? -1
            : fcntl(connection, F_DUPFD_CLOEXEC, LANDIN_DEBUGGER_ABOVE);
        close(input[1]);
        close(output[0]);
        input[1] = connection;
        output[0] = joined;
        if (joined < 0) {
            int status;
            if (connection >= 0) close(connection);
            kill(pid, SIGKILL);
            waitpid(pid, &status, 0);
            *child = 0;
            if (pipes) {
                close(program[0]);
                close(errors[0]);
            }
            return port == 0 ? LANDIN_DEBUGGER_NO_PORT
                : LANDIN_DEBUGGER_REFUSED;
        }
    }
    descriptors[0] = input[1];
    descriptors[1] = output[0];
    descriptors[2] = program[0];
    descriptors[3] = errors[0];
    return 0;

failed:
    free(environment);
    {
        int *all[4] = {input, output, program, errors};
        for (index = 0; index < 4; index++) {
            if (all[index][0] >= 0) close(all[index][0]);
            if (all[index][1] >= 0) close(all[index][1]);
        }
    }
    return error;
}

/* Wait up to MILLISECONDS, or without end when negative, until standard
   input, when WATCH_INPUT, or one of the read ends DESCRIPTORS[1..3] has
   bytes, an end or a hang-up.  READY[0] is standard input's, READY[1..3]
   those descriptors'; a descriptor of -1 is never ready.  0, or -1 when
   the host refuses. */
int landin_debugger_wait(const int descriptors[4], int milliseconds,
                         int watch_input, int ready[5])
{
    struct pollfd watched[4];
    int index;

    watched[0].fd = watch_input ? 0 : -1;
    for (index = 1; index < 4; index++)
        watched[index].fd = descriptors[index];
    for (index = 0; index < 4; index++) {
        watched[index].events = POLLIN;
        watched[index].revents = 0;
        ready[index] = 0;
    }
    ready[4] = 0;
    for (;;) {
        int got = poll(watched, 4, milliseconds);
        if (got >= 0)
            break;
        if (errno != EINTR)
            return -1;
    }
    for (index = 0; index < 4; index++)
        ready[index] = watched[index].fd >= 0
            && (watched[index].revents & (POLLIN | POLLHUP | POLLERR)) != 0;
    return 0;
}

/* The bytes read, 0 at the end, or -1 when the host refuses. */
long landin_debugger_read(int descriptor, char *into, long length)
{
    for (;;) {
        ssize_t got = read(descriptor, into, (size_t)length);
        if (got >= 0)
            return (long)got;
        if (errno != EINTR)
            return -1;
    }
}

/* 0 when every byte was written, -1 when the host refused one. */
int landin_debugger_write(int descriptor, const char *item, long length)
{
    long done = 0;

    while (done < length) {
        ssize_t wrote = write(descriptor, item + done, (size_t)(length - done));
        if (wrote < 0) {
            if (errno == EINTR)
                continue;
            return -1;
        }
        done += (long)wrote;
    }
    return 0;
}

/* Close the session's descriptors, which a debugger reading its input
   takes for the end, and reap CHILD within MILLISECONDS; past them, end
   its process group with SIGKILL and reap it.  STATUS is its exit status,
   or 128 plus the signal that ended it.  0, or -1 when it cannot be
   reaped. */
int landin_debugger_stop(int child, int descriptors[4], int milliseconds,
                         int *status)
{
    int index, word = 0;
    long waited = 0;
    pid_t reaped = 0;

    for (index = 0; index < 4; index++)
        if (descriptors[index] >= 0) {
            close(descriptors[index]);
            descriptors[index] = -1;
        }
    *status = -1;
    if (child <= 0)
        return 0;
    for (;;) {
        reaped = waitpid((pid_t)child, &word, WNOHANG);
        if (reaped < 0 && errno == EINTR)
            continue;
        if (reaped != 0 || waited >= milliseconds)
            break;
        {
            struct timespec pause = {0, 10 * 1000 * 1000};
            nanosleep(&pause, NULL);
            waited += 10;
        }
    }
    if (reaped == 0) {
        kill(-(pid_t)child, SIGKILL);
        kill((pid_t)child, SIGKILL);
        do {
            reaped = waitpid((pid_t)child, &word, 0);
        } while (reaped < 0 && errno == EINTR);
    }
    if (reaped < 0)
        return -1;
    *status = WIFEXITED(word) ? WEXITSTATUS(word)
        : WIFSIGNALED(word) ? 128 + WTERMSIG(word) : -1;
    return 0;
}
