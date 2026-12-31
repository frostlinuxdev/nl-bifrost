// test_android_file_identity.c — file ownership and the shared data folders as an Android app sees them.
//
// Runs with --android-runtime and an app id in a sandbox that has /data/data/app. Files the host account owns belong to
// the app in stat, fstat and statx, and /data and /data/data (the system's on Android) give the app only the permissions
// they give everyone.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

static int failures;
#define CHECK(cond, what) do { if (!(cond)) { printf("FAIL %s\n", what); failures++; } } while (0)

int main(void) {
    const char *file = "/data/data/app/own";
    struct stat st;
    CHECK(getuid() >= 10000, "the test runs with an app's uid");
    int fd = open(file, O_CREAT | O_RDWR, 0600);
    CHECK(fd >= 0, "the app creates a file in its own folder");
    CHECK(fstat(fd, &st) == 0 && st.st_uid == getuid() && st.st_gid == getgid(), "fstat gives the app as owner");
    CHECK(stat(file, &st) == 0 && st.st_uid == getuid() && st.st_gid == getgid(), "stat gives the app as owner");
    unsigned char extended[256] = {0};  // struct statx: stx_uid at 20, stx_gid at 24
    unsigned uid = 0, gid = 0;
    CHECK(syscall(SYS_statx, AT_FDCWD, file, 0, 0x7ff, extended) == 0, "statx answers");
    memcpy(&uid, extended + 20, 4);
    memcpy(&gid, extended + 24, 4);
    CHECK(uid == getuid() && gid == getgid(), "statx gives the app as owner");
    CHECK(access(file, R_OK | W_OK) == 0, "the app reads and writes its own file");
    CHECK(access("/data/data/app", R_OK | W_OK | X_OK) == 0, "the app's own folder is its own");
    // The folders are 0771 here, as on a device.
    const char *shared[] = {"/data", "/data/data", "/data/data/"};
    for (int i = 0; i < 3; i++) {
        CHECK(access(shared[i], F_OK) == 0 && access(shared[i], X_OK) == 0, "a shared data folder can be passed through");
        errno = 0;
        CHECK(access(shared[i], R_OK) == -1 && errno == EACCES, "a shared data folder can't be listed");
        errno = 0;
        CHECK(access(shared[i], W_OK) == -1 && errno == EACCES, "a shared data folder can't be written");
    }
    close(fd);
    unlink(file);
    printf(failures ? "test_android_file_identity: FAILED\n" : "test_android_file_identity: ALL PASS\n");
    return failures != 0;
}
