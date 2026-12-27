// Test framing with a private loopback peer, using synthetic bytes only.
#include "transport.h"
#include <algorithm>
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <sys/socket.h>
#include <sys/uio.h>
#include <vector>

// Force an interruption and short writes through the actual scatter/gather loop.
extern "C" ssize_t sendmsg(int fd, const msghdr * message, int flags) {
    static bool interrupted = false;
    if (!interrupted) {
        interrupted = true;
        errno = EINTR;
        return -1;
    }
    iovec parts[4];
    size_t available = 257;
    size_t n = 0;
    for (size_t i = 0; i < message->msg_iovlen && available; ++i) {
        parts[n] = message->msg_iov[i];
        parts[n].iov_len = std::min(available, parts[n].iov_len);
        available -= parts[n].iov_len;
        ++n;
    }
    msghdr limited = *message;
    limited.msg_iov = parts;
    limited.msg_iovlen = n;
    (void)flags;
    return ::writev(fd, limited.msg_iov, limited.msg_iovlen);
}

int main(int argc, char ** argv) {
    if (argc != 2) return 1;
    auto socket = socket_t::connect("127.0.0.1", std::atoi(argv[1]));
    if (!socket) return 2;
    const std::vector<uint8_t> meta(305, 0x41);
    const std::vector<uint8_t> payload(20480, 0x42);
    socket->tcp_snapshot("before");
    if (!socket->send_grouped(1, meta.data(), meta.size(), payload.data(), payload.size())) return 3;
    if (!socket->send_grouped(2, meta.data(), 12, nullptr, 0)) return 4;
    if (!socket->send_grouped(3, nullptr, 0, nullptr, 0)) return 5;
    uint8_t ack = 0;
    if (!socket->recv_data(&ack, 1) || ack != 42) return 6;
    socket->tcp_snapshot("after");
}
