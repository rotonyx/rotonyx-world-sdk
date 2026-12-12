#include "fdm/world/host/WsHub.h"

#include <arpa/inet.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <sys/eventfd.h>
#include <sys/socket.h>
#include <unistd.h>

#include <array>
#include <cerrno>
#include <cstring>
#include <vector>

namespace fdm::world_host {

namespace {

// SHA-1 (FIPS 180-1) and base64 (RFC 4648), for the handshake only. Own copy: this library depends on nothing but
// the C++ standard library.
std::array<std::uint8_t, 20> sha1(const std::string& data) {
    std::uint32_t h[5] = {0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0};
    std::vector<std::uint8_t> m(data.begin(), data.end());
    const std::uint64_t bits = static_cast<std::uint64_t>(m.size()) * 8;
    m.push_back(0x80);
    while (m.size() % 64 != 56) m.push_back(0);
    for (int i = 7; i >= 0; --i) m.push_back(static_cast<std::uint8_t>(bits >> (8 * i)));
    const auto rol = [](std::uint32_t x, int n) { return (x << n) | (x >> (32 - n)); };
    for (std::size_t off = 0; off < m.size(); off += 64) {
        std::uint32_t w[80];
        for (int i = 0; i < 16; ++i)
            w[i] = (std::uint32_t(m[off + 4 * i]) << 24) | (std::uint32_t(m[off + 4 * i + 1]) << 16) |
                   (std::uint32_t(m[off + 4 * i + 2]) << 8) | std::uint32_t(m[off + 4 * i + 3]);
        for (int i = 16; i < 80; ++i) w[i] = rol(w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16], 1);
        std::uint32_t a = h[0], b = h[1], c = h[2], d = h[3], e = h[4];
        for (int i = 0; i < 80; ++i) {
            std::uint32_t f, k;
            if (i < 20) f = (b & c) | (~b & d), k = 0x5A827999;
            else if (i < 40) f = b ^ c ^ d, k = 0x6ED9EBA1;
            else if (i < 60) f = (b & c) | (b & d) | (c & d), k = 0x8F1BBCDC;
            else f = b ^ c ^ d, k = 0xCA62C1D6;
            const std::uint32_t t = rol(a, 5) + f + e + k + w[i];
            e = d, d = c, c = rol(b, 30), b = a, a = t;
        }
        h[0] += a, h[1] += b, h[2] += c, h[3] += d, h[4] += e;
    }
    std::array<std::uint8_t, 20> out{};
    for (int i = 0; i < 5; ++i)
        for (int j = 0; j < 4; ++j) out[static_cast<std::size_t>(4 * i + j)] = static_cast<std::uint8_t>(h[i] >> (24 - 8 * j));
    return out;
}

std::string base64(const std::uint8_t* d, std::size_t n) {
    static constexpr char kB64[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    std::string out;
    for (std::size_t i = 0; i < n; i += 3) {
        const std::uint32_t v = (std::uint32_t(d[i]) << 16) | (i + 1 < n ? std::uint32_t(d[i + 1]) << 8 : 0) |
                                (i + 2 < n ? std::uint32_t(d[i + 2]) : 0);
        out += kB64[(v >> 18) & 63];
        out += kB64[(v >> 12) & 63];
        out += i + 1 < n ? kB64[(v >> 6) & 63] : '=';
        out += i + 2 < n ? kB64[v & 63] : '=';
    }
    return out;
}

// HTTP header value, header name case-insensitive; empty = none.
std::string header(const std::string& req, const std::string& name) {
    std::string lower = req;
    for (char& ch : lower) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
    std::string key = "\r\n" + name + ":";
    for (char& ch : key) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
    const auto p = lower.find(key);
    if (p == std::string::npos) return {};
    std::size_t a = p + key.size();
    const std::size_t e = req.find("\r\n", a);
    while (a < e && req[a] == ' ') ++a;
    std::size_t b = e;
    while (b > a && req[b - 1] == ' ') --b;
    return req.substr(a, b - a);
}

}  // namespace

std::string websocket_accept(const std::string& key) {
    const auto h = sha1(key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11");
    return base64(h.data(), h.size());
}

WsHub::WsHub() : wake_fd_(::eventfd(0, EFD_NONBLOCK | EFD_CLOEXEC)) {}

WsHub::~WsHub() {
    shutdown();
    if (wake_fd_ >= 0) ::close(wake_fd_);
}

void WsHub::wake() {
    const std::uint64_t one = 1;
    if (wake_fd_ < 0) return;
    [[maybe_unused]] const auto n = ::write(wake_fd_, &one, sizeof one);
}

bool WsHub::listen(const std::string& bind, std::uint16_t port, std::string* error) {
    shutdown();
    listen_fd_ = ::socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC | SOCK_NONBLOCK, 0);
    const int one = 1;
    ::setsockopt(listen_fd_, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
    sockaddr_in a{};
    a.sin_family = AF_INET;
    a.sin_port = htons(port);
    if (::inet_pton(AF_INET, bind.c_str(), &a.sin_addr) != 1) {
        if (error) *error = "bad listen address " + bind;
        shutdown();
        return false;
    }
    if (::bind(listen_fd_, reinterpret_cast<sockaddr*>(&a), sizeof a) != 0 || ::listen(listen_fd_, 16) != 0) {
        if (error) *error = "cannot listen on " + bind + ":" + std::to_string(port) + ": " + std::strerror(errno);
        shutdown();
        return false;
    }
    socklen_t len = sizeof a;
    ::getsockname(listen_fd_, reinterpret_cast<sockaddr*>(&a), &len);
    port_ = ntohs(a.sin_port);
    return true;
}

void WsHub::shutdown() {
    for (auto& [id, c] : clients_) ::close(c.fd);
    clients_.clear();
    if (listen_fd_ >= 0) ::close(listen_fd_);
    listen_fd_ = -1;
}

void WsHub::poll(int timeout_ms) {
    std::vector<pollfd> fds;
    std::vector<ClientId> ids;
    fds.push_back({listen_fd_, POLLIN, 0});
    fds.push_back({wake_fd_, POLLIN, 0});
    for (auto& [id, c] : clients_) {
        fds.push_back({c.fd, static_cast<short>(POLLIN | (c.tx.empty() ? 0 : POLLOUT)), 0});
        ids.push_back(id);
    }
    if (::poll(fds.data(), fds.size(), timeout_ms) <= 0) return;
    if (fds[1].revents & POLLIN) {
        std::uint64_t n = 0;
        [[maybe_unused]] const auto r = ::read(wake_fd_, &n, sizeof n);
    }

    if (fds[0].revents & POLLIN) {
        for (;;) {
            sockaddr_in a{};
            socklen_t len = sizeof a;
            const int fd = ::accept4(listen_fd_, reinterpret_cast<sockaddr*>(&a), &len, SOCK_NONBLOCK | SOCK_CLOEXEC);
            if (fd < 0) break;
            const int one = 1;
            ::setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &one, sizeof one);  // poses go out at once, no Nagle batching
            char ip[INET_ADDRSTRLEN] = {};
            ::inet_ntop(AF_INET, &a.sin_addr, ip, sizeof ip);
            Client c;
            c.fd = fd;
            c.peer = ip;
            clients_.emplace(next_++, std::move(c));
        }
    }
    std::vector<ClientId> dead;
    for (std::size_t i = 0; i < ids.size(); ++i) {
        const auto it = clients_.find(ids[i]);
        if (it == clients_.end()) continue;
        Client& c = it->second;
        const short ev = fds[i + 2].revents;
        if (ev & (POLLERR | POLLHUP | POLLNVAL) && !(ev & POLLIN)) {
            dead.push_back(ids[i]);
            continue;
        }
        if (ev & POLLIN) {
            char buf[65536];
            bool gone = false;
            for (;;) {
                const ssize_t n = ::recv(c.fd, buf, sizeof buf, 0);
                if (n > 0) {
                    c.rx.append(buf, static_cast<std::size_t>(n));
                    continue;
                }
                if (n == 0 || (errno != EAGAIN && errno != EWOULDBLOCK)) gone = true;
                break;
            }
            if (!c.open && !handshake(c)) gone = true;
            if (c.open && !frames(ids[i], c)) gone = true;
            if (gone) {
                dead.push_back(ids[i]);
                continue;
            }
        }
        if (!c.tx.empty()) {
            const ssize_t n = ::send(c.fd, c.tx.data(), c.tx.size(), MSG_NOSIGNAL);
            if (n > 0) c.tx.erase(0, static_cast<std::size_t>(n));
            else if (n < 0 && errno != EAGAIN && errno != EWOULDBLOCK) dead.push_back(ids[i]);
        }
        if (c.closing && c.tx.empty()) dead.push_back(ids[i]);
    }
    for (ClientId id : dead) drop(id);
}

bool WsHub::handshake(Client& c) {
    const auto end = c.rx.find("\r\n\r\n");
    if (end == std::string::npos) return c.rx.size() < 16384;  // wait for the end of the headers
    const std::string req = c.rx.substr(0, end + 2);
    c.rx.erase(0, end + 4);
    const std::string key = header(req, "Sec-WebSocket-Key");
    if (req.rfind("GET ", 0) != 0 || key.empty()) {
        c.tx = "HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\nConnection: close\r\n\r\n";
        c.closing = true;
        return true;
    }
    c.tx += "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " +
            websocket_accept(key) + "\r\n\r\n";
    c.open = true;
    for (auto& [id, cl] : clients_)
        if (&cl == &c && h_.connected) h_.connected(id, c.peer);
    return true;
}

bool WsHub::frames(ClientId id, Client& c) {
    for (;;) {
        const auto& rx = c.rx;
        if (rx.size() < 2) return true;
        const auto b0 = static_cast<std::uint8_t>(rx[0]), b1 = static_cast<std::uint8_t>(rx[1]);
        const bool fin = b0 & 0x80, masked = b1 & 0x80;
        const std::uint8_t op = b0 & 0x0F;
        std::uint64_t len = b1 & 0x7F;
        std::size_t pos = 2;
        if (len == 126) {
            if (rx.size() < 4) return true;
            len = (std::uint64_t(static_cast<std::uint8_t>(rx[2])) << 8) | static_cast<std::uint8_t>(rx[3]);
            pos = 4;
        } else if (len == 127) {
            if (rx.size() < 10) return true;
            len = 0;
            for (int i = 0; i < 8; ++i) len = (len << 8) | static_cast<std::uint8_t>(rx[2 + i]);
            pos = 10;
        }
        if (!masked) return false;  // RFC: a client must mask
        if (len > max_message_) return false;
        if (rx.size() < pos + 4 + len) return true;
        std::string payload = rx.substr(pos + 4, static_cast<std::size_t>(len));
        for (std::size_t i = 0; i < payload.size(); ++i) payload[i] ^= rx[pos + (i & 3)];
        c.rx.erase(0, pos + 4 + static_cast<std::size_t>(len));
        switch (op) {
            case 0x0:  // continuation
                c.msg += payload;
                break;
            case 0x1:
            case 0x2:
                c.msg = std::move(payload);
                c.msg_binary = op == 0x2;
                break;
            case 0x8:
                frame(c, 0x8, {});
                c.closing = true;
                return true;
            case 0x9:
                frame(c, 0xA, payload);
                continue;
            case 0xA:
                continue;
            default:
                return false;
        }
        if (c.msg.size() > max_message_) return false;
        if (fin && (op <= 0x2)) {
            const std::string msg = std::move(c.msg);
            c.msg.clear();
            if (h_.message) h_.message(id, msg, c.msg_binary);
            if (!clients_.contains(id)) return true;  // the handler closed the client
        }
    }
}

void WsHub::frame(Client& c, std::uint8_t opcode, std::string_view data) {
    char head[10];
    std::size_t n = 0;
    head[n++] = static_cast<char>(0x80 | opcode);
    if (data.size() < 126) {
        head[n++] = static_cast<char>(data.size());
    } else if (data.size() < 65536) {
        head[n++] = 126;
        head[n++] = static_cast<char>(data.size() >> 8);
        head[n++] = static_cast<char>(data.size());
    } else {
        head[n++] = 127;
        for (int i = 7; i >= 0; --i) head[n++] = static_cast<char>(static_cast<std::uint64_t>(data.size()) >> (8 * i));
    }
    c.tx.append(head, n);
    c.tx.append(data);
}

void WsHub::send(ClientId id, std::string_view data, bool binary) {
    const auto it = clients_.find(id);
    if (it == clients_.end() || !it->second.open || it->second.closing) return;
    Client& c = it->second;
    if (c.tx.size() + data.size() > kMaxQueue) {
        c.tx.clear();
        c.closing = true;  // cannot keep up with the world
        return;
    }
    frame(c, binary ? 0x2 : 0x1, data);
}

std::size_t WsHub::queued(ClientId id) const {
    const auto it = clients_.find(id);
    return it == clients_.end() ? 0 : it->second.tx.size();
}

void WsHub::close(ClientId id) {
    const auto it = clients_.find(id);
    if (it == clients_.end()) return;
    frame(it->second, 0x8, {});
    it->second.closing = true;
}

void WsHub::drop(ClientId id) {
    const auto it = clients_.find(id);
    if (it == clients_.end()) return;
    const bool was_open = it->second.open;
    ::close(it->second.fd);
    clients_.erase(it);
    if (was_open && h_.disconnected) h_.disconnected(id);
}

}  // namespace fdm::world_host
