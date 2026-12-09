#pragma once

#include <cstdint>
#include <string>
#include <vector>

// WebSocket client (RFC 6455) for C++ participants of the world (the flight engine's world driver uses it). No threads:
// connect() waits for the handshake up to a timeout, then send() and poll() from the owner's thread. Client frames are masked.
namespace fdm::world_host {

class WsClient {
public:
    struct Message {
        std::string data;
        bool binary = false;
    };
    ~WsClient() { close(); }

    // url: ws://HOST:PORT/path. false + error = not connected.
    bool connect(const std::string& url, int timeout_ms, std::string* error);
    bool connected() const { return fd_ >= 0; }
    bool send(const std::string& data, bool binary);
    // Take what arrived (wait up to timeout_ms). If the link breaks, connected() becomes false.
    std::vector<Message> poll(int timeout_ms);
    void close();

private:
    bool flush();
    int fd_ = -1;
    std::string rx_, tx_, msg_;
    bool msg_binary_ = false;
    std::uint32_t mask_seed_ = 0x9E3779B9u;
};

}  // namespace fdm::world_host
