#include "fdm/world/host/WsClient.h"

#include "Net.h"

#include <chrono>
#include <cstring>

#include "fdm/world/host/WsHub.h"

namespace fdm::world_host {

namespace {
std::int64_t now_ms() {
    return std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
}
}  // namespace

bool WsClient::connect(const std::string& url, int timeout_ms, std::string* error) {
    close();
    const auto fail = [&](const std::string& why) {
        if (error) *error = why;
        close();
        return false;
    };
    if (url.rfind("ws://", 0) != 0) return fail("only ws:// URLs: " + url);
    std::string rest = url.substr(5);
    const auto slash = rest.find('/');
    const std::string path = slash == std::string::npos ? "/" : rest.substr(slash);
    const std::string hostport = rest.substr(0, slash);
    const auto colon = hostport.rfind(':');
    const std::string host = hostport.substr(0, colon);
    const std::string port = colon == std::string::npos ? "80" : hostport.substr(colon + 1);

    net::start();
    addrinfo hints{}, *res = nullptr;
    hints.ai_family = AF_INET;
    hints.ai_socktype = SOCK_STREAM;
    if (::getaddrinfo(host.c_str(), port.c_str(), &hints, &res) != 0 || !res) return fail("cannot resolve " + host);
    fd_ = net::tcp_socket();
    const int rc = ::connect(static_cast<decltype(net::PollFd{}.fd)>(fd_), res->ai_addr, static_cast<int>(res->ai_addrlen));
    const bool on_its_way = rc == 0 || net::in_progress();
    const std::string why = on_its_way ? "" : net::last_error();
    ::freeaddrinfo(res);
    if (!on_its_way) return fail("connect: " + why);
    const std::int64_t deadline = now_ms() + timeout_ms;
    net::PollFd p = net::poll_of(fd_, POLLOUT);
    if (net::poll_all(&p, 1, timeout_ms) <= 0) return fail("connect timeout " + url);
    if (const int err = net::socket_error(fd_); err != 0) return fail("connect: " + net::error_text(err));
    net::set_option(fd_, IPPROTO_TCP, TCP_NODELAY, 1);

    const std::string key = "dGhlIHNhbXBsZSBub25jZQ==";  // the key is not secret: the server only proves it speaks the protocol
    tx_ = "GET " + path + " HTTP/1.1\r\nHost: " + hostport + "\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
          "Sec-WebSocket-Key: " + key + "\r\nSec-WebSocket-Version: 13\r\n\r\n";
    while (now_ms() < deadline) {
        if (!flush()) return fail("handshake send failed");
        net::PollFd q = net::poll_of(fd_, POLLIN);
        if (net::poll_all(&q, 1, 20) > 0) {
            char buf[4096];
            const long long n = net::recv_some(fd_, buf, sizeof buf);
            if (n <= 0) return fail("closed during handshake");
            rx_.append(buf, static_cast<std::size_t>(n));
        }
        const auto end = rx_.find("\r\n\r\n");
        if (end == std::string::npos) continue;
        const std::string head = rx_.substr(0, end);
        rx_.erase(0, end + 4);
        if (head.find(" 101") == std::string::npos || head.find(websocket_accept(key)) == std::string::npos)
            return fail("not a WebSocket server: " + head.substr(0, head.find("\r\n")));
        return true;
    }
    return fail("handshake timeout");
}

void WsClient::close() {
    net::close_socket(fd_);
    fd_ = -1;
    rx_.clear(), tx_.clear(), msg_.clear();
}

bool WsClient::flush() {
    while (!tx_.empty()) {
        const long long n = net::send_some(fd_, tx_.data(), tx_.size());
        if (n > 0) {
            tx_.erase(0, static_cast<std::size_t>(n));
            continue;
        }
        if (n < 0 && net::would_block()) return true;  // write the rest next time
        return false;
    }
    return true;
}

bool WsClient::send(const std::string& data, bool binary) {
    if (fd_ < 0) return false;
    if (tx_.size() > (8u << 20)) {  // the server does not read: do not queue forever
        close();
        return false;
    }
    std::string f;
    f.push_back(static_cast<char>(0x80 | (binary ? 0x2 : 0x1)));
    if (data.size() < 126) {
        f.push_back(static_cast<char>(0x80 | data.size()));
    } else if (data.size() < 65536) {
        f.push_back(static_cast<char>(0x80 | 126));
        f.push_back(static_cast<char>(data.size() >> 8));
        f.push_back(static_cast<char>(data.size()));
    } else {
        f.push_back(static_cast<char>(0x80 | 127));
        for (int i = 7; i >= 0; --i) f.push_back(static_cast<char>(static_cast<std::uint64_t>(data.size()) >> (8 * i)));
    }
    mask_seed_ = mask_seed_ * 1664525u + 1013904223u;  // the mask need not be cryptographic on a local network
    char mask[4];
    std::memcpy(mask, &mask_seed_, 4);
    f.append(mask, 4);
    const std::size_t at = f.size();
    f += data;
    for (std::size_t i = 0; i < data.size(); ++i) f[at + i] ^= mask[i & 3];
    tx_ += f;
    if (!flush()) {
        close();
        return false;
    }
    return true;
}

std::vector<WsClient::Message> WsClient::poll(int timeout_ms) {
    std::vector<Message> out;
    if (fd_ < 0) return out;
    if (!flush()) {
        close();
        return out;
    }
    net::PollFd p = net::poll_of(fd_, POLLIN);
    if (net::poll_all(&p, 1, timeout_ms) > 0) {
        char buf[65536];
        for (;;) {
            const long long n = net::recv_some(fd_, buf, sizeof buf);
            if (n > 0) {
                rx_.append(buf, static_cast<std::size_t>(n));
                continue;
            }
            if (n == 0 || !net::would_block()) {
                close();
                return out;
            }
            break;
        }
    }
    for (;;) {
        if (rx_.size() < 2) break;
        const auto b0 = static_cast<std::uint8_t>(rx_[0]), b1 = static_cast<std::uint8_t>(rx_[1]);
        std::uint64_t len = b1 & 0x7F;
        std::size_t pos = 2;
        if (len == 126) {
            if (rx_.size() < 4) break;
            len = (std::uint64_t(static_cast<std::uint8_t>(rx_[2])) << 8) | static_cast<std::uint8_t>(rx_[3]);
            pos = 4;
        } else if (len == 127) {
            if (rx_.size() < 10) break;
            len = 0;
            for (int i = 0; i < 8; ++i) len = (len << 8) | static_cast<std::uint8_t>(rx_[2 + i]);
            pos = 10;
        }
        if (rx_.size() < pos + len) break;
        std::string payload = rx_.substr(pos, static_cast<std::size_t>(len));
        rx_.erase(0, pos + static_cast<std::size_t>(len));
        const std::uint8_t op = b0 & 0x0F;
        if (op == 0x8) {
            close();
            return out;
        }
        if (op == 0x9 || op == 0xA) continue;  // ping from the server is rare; no pong needed on a local network
        if (op == 0x1 || op == 0x2) {
            msg_ = std::move(payload);
            msg_binary_ = op == 0x2;
        } else {
            msg_ += payload;
        }
        if (b0 & 0x80) out.push_back({std::move(msg_), msg_binary_}), msg_.clear();
    }
    return out;
}

}  // namespace fdm::world_host
