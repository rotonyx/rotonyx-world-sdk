#pragma once

#include <cstdint>
#include <functional>
#include <map>
#include <string>
#include <string_view>

// Сервер WebSocket (RFC 6455) на много клиентов — для хоста мира (урок 88). Без сторонних библиотек и без своих
// потоков: poll() по всем сокетам вызывает тот, кто им владеет (HostServer — из своего потока). Поэтому всё состояние
// хоста живёт в одном потоке и замки ему не нужны.
//
// Принимает текстовые и двоичные сообщения (склеивает продолжения), отвечает на ping, закрывает по close. Отправка —
// в очередь клиента, пишется, когда сокет готов (медленный клиент не держит остальных); очередь больше kMaxQueue —
// клиент отключается: он не успевает за миром.
namespace fdm::world_host {

class WsHub {
public:
    using ClientId = std::uint64_t;
    struct Handlers {
        std::function<void(ClientId, const std::string& peer)> connected;
        std::function<void(ClientId, std::string_view data, bool binary)> message;
        std::function<void(ClientId)> disconnected;
    };
    static constexpr std::size_t kMaxQueue = 16u << 20;  // байт в очереди на отправку одному клиенту

    WsHub() = default;
    ~WsHub();
    WsHub(const WsHub&) = delete;
    WsHub& operator=(const WsHub&) = delete;

    // bind "127.0.0.1" — только этот компьютер, "0.0.0.0" — сеть. port 0 — любой свободный (port() скажет какой).
    bool listen(const std::string& bind, std::uint16_t port, std::string* error);
    std::uint16_t port() const { return port_; }
    void set_handlers(Handlers h) { h_ = std::move(h); }
    void set_max_message(std::size_t bytes) { max_message_ = bytes; }

    // Один проход: принять новых, прочитать, записать. Ждёт событий не дольше timeout_ms.
    void poll(int timeout_ms);
    void send(ClientId id, std::string_view data, bool binary);
    void close(ClientId id);           // закрыть (после отправки очереди)
    std::size_t clients() const { return clients_.size(); }
    void shutdown();

private:
    struct Client {
        int fd = -1;
        std::string peer;
        bool open = false;             // рукопожатие пройдено
        bool closing = false;          // закрыть, когда очередь уйдёт
        std::string rx, tx;            // принятые и ждущие отправки байты
        std::string msg;               // собираемое сообщение (кадры-продолжения)
        bool msg_binary = false;
    };
    bool handshake(Client& c);
    bool frames(ClientId id, Client& c);   // false — клиента закрыть
    void frame(Client& c, std::uint8_t opcode, std::string_view data);
    void drop(ClientId id);

    int listen_fd_ = -1;
    std::uint16_t port_ = 0;
    std::size_t max_message_ = 4u << 20;
    ClientId next_ = 1;
    std::map<ClientId, Client> clients_;
    Handlers h_;
};

// Ответ на Sec-WebSocket-Key: base64(SHA-1(key + GUID)) — вынесено, чтобы проверить тестом по RFC.
std::string websocket_accept(const std::string& key);

}  // namespace fdm::world_host
