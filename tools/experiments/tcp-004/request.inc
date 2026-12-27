// Linux TCP only. Preserve the existing command, length, metadata and payload layout.
bool socket_t::send_grouped(uint8_t cmd, const void * input, size_t input_size,
                            const void * payload, size_t payload_size) {
    if (pimpl->use_rdma || input_size > SIZE_MAX - payload_size) return false;
    const size_t length = input_size + payload_size;
    static_assert(sizeof(length) == 8);
    iovec parts[] = {
        {&cmd, sizeof(cmd)}, {const_cast<size_t *>(&length), sizeof(length)},
        {const_cast<void *>(input), input_size}, {const_cast<void *>(payload), payload_size}
    };
    msghdr message{};
    message.msg_iov = parts;
    message.msg_iovlen = 4;
    while (message.msg_iovlen) {
        auto & first = *message.msg_iov;
        if (!first.iov_len) {
            ++message.msg_iov;
            --message.msg_iovlen;
            continue;
        }
        ssize_t sent;
        {
            lab::Span call("sendmsg");
            sent = ::sendmsg(pimpl->fd, &message, MSG_NOSIGNAL);
        }
        if (sent < 0 && errno == EINTR) continue;
        if (sent <= 0) return false;
        size_t consumed = static_cast<size_t>(sent);
        while (consumed) {
            auto & part = *message.msg_iov;
            if (consumed < part.iov_len) {
                part.iov_base = static_cast<char *>(part.iov_base) + consumed;
                part.iov_len -= consumed;
                break;
            }
            consumed -= part.iov_len;
            ++message.msg_iov;
            --message.msg_iovlen;
        }
    }
    return flush();
}

void socket_t::tcp_snapshot(const char * phase) {
    if (!std::getenv("LAB_TCP_INFO")) return;
    tcp_info info{};
    socklen_t size = sizeof(info);
    if (getsockopt(pimpl->fd, IPPROTO_TCP, TCP_INFO, &info, &size) != 0 ||
        size < offsetof(tcp_info, tcpi_dsack_dups) + sizeof(info.tcpi_dsack_dups)) {
        std::fprintf(stderr, "TCP_INFO unavailable\n");
        return;
    }
    std::fprintf(stderr, "TCP %lld %s %u %u %u %llu %u %u %u\n", lab::now(), phase,
                 info.tcpi_rto, info.tcpi_rtt, info.tcpi_total_retrans,
                 static_cast<unsigned long long>(info.tcpi_bytes_retrans), info.tcpi_dsack_dups,
                 info.tcpi_unacked, info.tcpi_snd_cwnd);
}
