#include "Net.h"

#include <cerrno>
#include <cstdint>
#include <cstring>
#include <mutex>

#ifndef _WIN32
#include <fcntl.h>
#include <sys/eventfd.h>
#include <unistd.h>
#endif

namespace fdm::world_host::net {

#ifdef _WIN32

void start() {
    static std::once_flag once;
    std::call_once(once, [] {
        WSADATA d;
        WSAStartup(MAKEWORD(2, 2), &d);
    });
}

namespace {
SOCKET sock(int fd) { return static_cast<SOCKET>(fd); }
int non_blocking(SOCKET s) {
    if (s == INVALID_SOCKET) return -1;
    u_long on = 1;
    ioctlsocket(s, FIONBIO, &on);
    return static_cast<int>(s);
}
}  // namespace

int tcp_socket() {
    start();
    return non_blocking(::socket(AF_INET, SOCK_STREAM, 0));
}
int accept_from(int listen_fd, sockaddr_in* a) {
    int len = sizeof *a;
    return non_blocking(::accept(sock(listen_fd), reinterpret_cast<sockaddr*>(a), &len));
}
void close_socket(int fd) {
    if (fd >= 0) ::closesocket(sock(fd));
}
void set_option(int fd, int level, int name, int value) {
    ::setsockopt(sock(fd), level, name, reinterpret_cast<const char*>(&value), sizeof value);
}
// Windows' SO_REUSEADDR lets a second program take a port that is in use; the exclusive flag is the one that means
// "ours alone" (and a closed listener frees the port at once there).
void listen_alone(int fd) { set_option(fd, SOL_SOCKET, SO_EXCLUSIVEADDRUSE, 1); }
int socket_error(int fd) {
    int err = 0, len = sizeof err;
    ::getsockopt(sock(fd), SOL_SOCKET, SO_ERROR, reinterpret_cast<char*>(&err), &len);
    return err;
}
PollFd poll_of(int fd, short events) {
    PollFd p{};
    p.fd = sock(fd);
    p.events = events;
    return p;
}
int poll_all(PollFd* fds, std::size_t n, int timeout_ms) { return ::WSAPoll(fds, static_cast<ULONG>(n), timeout_ms); }
long long recv_some(int fd, char* buf, std::size_t n) { return ::recv(sock(fd), buf, static_cast<int>(n), 0); }
long long send_some(int fd, const char* data, std::size_t n) {
    return ::send(sock(fd), data, static_cast<int>(n > 1u << 30 ? 1u << 30 : n), 0);
}
bool would_block() { return WSAGetLastError() == WSAEWOULDBLOCK; }
bool in_progress() { return WSAGetLastError() == WSAEWOULDBLOCK || WSAGetLastError() == WSAEINPROGRESS; }
std::string error_text(int code) { return "socket error " + std::to_string(code); }
std::string last_error() { return error_text(WSAGetLastError()); }

// A UDP socket on the loopback connected to itself: a datagram sent to it makes it readable.
int wake_open() {
    start();
    const SOCKET s = ::socket(AF_INET, SOCK_DGRAM, 0);
    if (s == INVALID_SOCKET) return -1;
    sockaddr_in a{};
    a.sin_family = AF_INET;
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    int len = sizeof a;
    if (::bind(s, reinterpret_cast<sockaddr*>(&a), sizeof a) != 0 || ::getsockname(s, reinterpret_cast<sockaddr*>(&a), &len) != 0 ||
        ::connect(s, reinterpret_cast<sockaddr*>(&a), sizeof a) != 0) {
        ::closesocket(s);
        return -1;
    }
    return non_blocking(s);
}
void wake_signal(int fd) {
    const char one = 1;
    if (fd >= 0) ::send(sock(fd), &one, 1, 0);
}
void wake_drain(int fd) {
    char buf[64];
    while (fd >= 0 && ::recv(sock(fd), buf, sizeof buf, 0) > 0) {}
}
void wake_close(int fd) { close_socket(fd); }

#else

void start() {}
int tcp_socket() { return ::socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC | SOCK_NONBLOCK, 0); }
int accept_from(int listen_fd, sockaddr_in* a) {
    socklen_t len = sizeof *a;
    return ::accept4(listen_fd, reinterpret_cast<sockaddr*>(a), &len, SOCK_NONBLOCK | SOCK_CLOEXEC);
}
void close_socket(int fd) {
    if (fd >= 0) ::close(fd);
}
void set_option(int fd, int level, int name, int value) { ::setsockopt(fd, level, name, &value, sizeof value); }
void listen_alone(int fd) { set_option(fd, SOL_SOCKET, SO_REUSEADDR, 1); }
int socket_error(int fd) {
    int err = 0;
    socklen_t len = sizeof err;
    ::getsockopt(fd, SOL_SOCKET, SO_ERROR, &err, &len);
    return err;
}
PollFd poll_of(int fd, short events) { return PollFd{fd, events, 0}; }
int poll_all(PollFd* fds, std::size_t n, int timeout_ms) { return ::poll(fds, n, timeout_ms); }
long long recv_some(int fd, char* buf, std::size_t n) { return ::recv(fd, buf, n, 0); }
long long send_some(int fd, const char* data, std::size_t n) { return ::send(fd, data, n, MSG_NOSIGNAL); }
bool would_block() { return errno == EAGAIN || errno == EWOULDBLOCK; }
bool in_progress() { return errno == EINPROGRESS; }
std::string error_text(int code) { return std::strerror(code); }
std::string last_error() { return error_text(errno); }

int wake_open() { return ::eventfd(0, EFD_NONBLOCK | EFD_CLOEXEC); }
void wake_signal(int fd) {
    const std::uint64_t one = 1;
    if (fd < 0) return;
    [[maybe_unused]] const auto n = ::write(fd, &one, sizeof one);
}
void wake_drain(int fd) {
    std::uint64_t n = 0;
    [[maybe_unused]] const auto r = ::read(fd, &n, sizeof n);
}
void wake_close(int fd) {
    if (fd >= 0) ::close(fd);
}

#endif

}  // namespace fdm::world_host::net
