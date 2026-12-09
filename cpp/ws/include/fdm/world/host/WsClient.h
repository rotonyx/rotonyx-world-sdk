#pragma once

#include <cstdint>
#include <string>
#include <vector>

// Клиент WebSocket (RFC 6455) для участников мира на C++ (урок 91: драйвер rotonyx-world). Без потоков: connect()
// ждёт рукопожатия не дольше таймаута, дальше send() и poll() из потока владельца. Кадры клиента маскируются (RFC).
namespace fdm::world_host {

class WsClient {
public:
    struct Message {
        std::string data;
        bool binary = false;
    };
    ~WsClient() { close(); }

    // url: ws://HOST:PORT/путь. false + error — не подключились.
    bool connect(const std::string& url, int timeout_ms, std::string* error);
    bool connected() const { return fd_ >= 0; }
    bool send(const std::string& data, bool binary);
    // Принять, что пришло (ждать не дольше timeout_ms). Связь оборвалась — connected() станет false.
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
