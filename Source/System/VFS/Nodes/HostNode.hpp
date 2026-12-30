// HostNode.hpp — wraps a host file descriptor.
//
// HostNode is the "passthrough" Node: every operation is forwarded to
// the host kernel via the wrapped fd. Used for regular files, pipes,
// sockets, /dev/null, /dev/zero, /dev/urandom, /dev/tty, /dev/ptmx,
// /dev/pts/*, and any guest path that isn't claimed by procfs or devfs.
#pragma once
#include "System/VFS/Nodes/Node.hpp"
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <utility>
namespace arm64emu::yggdrasil {
class HostNode : public Node {
public:
    explicit HostNode(int fd, int flags, std::string guest_path = {})
        : fd_(fd), flags_(flags), guest_path_(std::move(guest_path)) {}
    ~HostNode() override { if (fd_ >= 0) ::close(fd_); }
    const std::string& guest_path() const override { return guest_path_; }
    ssize_t read(uint64_t off, void* buf, size_t n) override;
    ssize_t write(uint64_t off, const void* buf, size_t n) override;
    ssize_t lseek(int64_t off, int whence) override;
    int     fstat(struct stat* st) override;
    int     ioctl(uint32_t request, uint64_t argp, Memory& mem) override;
    int     ioctl_thread(uint32_t request, uint64_t argp, Memory& mem, CPU& cpu, FdTable& fds) override;
    bool    seekable() const override { return true; }
    int     flags() const override { return flags_; }
    void    set_flags(int f) override { flags_ = f; }
    int host_fd() const override { return fd_; }
private:
    int fd_;
    int flags_;
    std::string guest_path_;
};
} // namespace arm64emu::yggdrasil
