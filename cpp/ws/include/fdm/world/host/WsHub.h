#pragma once

#include <cstdint>
#include <functional>
#include <map>
#include <string>
#include <string_view>

// Multi-client WebSocket server (RFC 6455) for world servers. No third-party libraries and no threads of its own:
// poll() over all sockets is called by its owner (HostServer — from its own thread). So the whole server state
// lives in one thread and needs no locks.
//
// Takes text and binary messages (joins continuations), answers ping, closes on close. Sending goes to the client's
// queue and is written when the socket is ready (a slow client does not hold the others back); a queue over kMaxQueue
// disconnects the client: it cannot keep up with the world.
namespace fdm::world_host {

class WsHub {
public:
    using ClientId = std::uint64_t;
    struct Handlers {
        std::function<void(ClientId, const std::string& peer)> connected;
        std::function<void(ClientId, std::string_view data, bool binary)> message;
        std::function<void(ClientId)> disconnected;
    };
    static constexpr std::size_t kMaxQueue = 16u << 20;  // bytes queued for sending to one client

    WsHub();
    ~WsHub();
    WsHub(const WsHub&) = delete;
    WsHub& operator=(const WsHub&) = delete;

    // bind "127.0.0.1" = this computer only, "0.0.0.0" = the network. port 0 = any free port (port() tells which).
    bool listen(const std::string& bind, std::uint16_t port, std::string* error);
    std::uint16_t port() const { return port_; }
    void set_handlers(Handlers h) { h_ = std::move(h); }
    void set_max_message(std::size_t bytes) { max_message_ = bytes; }

    // One pass: accept new clients, read, write. Waits for events up to timeout_ms, or until wake().
    void poll(int timeout_ms);
    // From any thread: end the current or the next poll() wait at once (the owner has other work, e.g. messages from
    // participants in the same process).
    void wake();
    void send(ClientId id, std::string_view data, bool binary);
    // Bytes waiting in the client's queue: a sender of bulk data (world chunks) paces itself by it instead of
    // running into kMaxQueue.
    std::size_t queued(ClientId id) const;
    void close(ClientId id);           // close (after the queue is sent)
    std::size_t clients() const { return clients_.size(); }
    void shutdown();

private:
    struct Client {
        int fd = -1;
        std::string peer;
        bool open = false;             // handshake done
        bool closing = false;          // close when the queue is empty
        std::string rx, tx;            // received bytes and bytes waiting to be sent
        std::string msg;               // message being assembled (continuation frames)
        bool msg_binary = false;
    };
    bool handshake(Client& c);
    bool frames(ClientId id, Client& c);   // false = close the client
    void frame(Client& c, std::uint8_t opcode, std::string_view data);
    void drop(ClientId id);

    int listen_fd_ = -1;
    int wake_fd_ = -1;                 // eventfd: wake() writes, poll() waits on it and drains it
    std::uint16_t port_ = 0;
    std::size_t max_message_ = 4u << 20;
    ClientId next_ = 1;
    std::map<ClientId, Client> clients_;
    Handlers h_;
};

// Answer to Sec-WebSocket-Key: base64(SHA-1(key + GUID)) — separate so a test can check it against the RFC.
std::string websocket_accept(const std::string& key);

}  // namespace fdm::world_host
