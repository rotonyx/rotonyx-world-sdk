#pragma once

#include <array>
#include <cstdint>
#include <optional>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

#include <nlohmann/json.hpp>

// Протокол Rotonyx World v1 (урок 87, docs/world-protocol.md): как участники (вьюер, физика, скрипты) говорят с хостом
// мира. Эта библиотека — общий контракт для всех сторон: хоста, вьюера, драйвера Rotonyx, Python SDK. Поэтому она не
// знает движка (ни fdm_core, ни fdm_world) — только JSON и байты. Всё, что приходит из сети, проверяется здесь строго:
// неверное сообщение — ProtocolError с кодом из протокола, а не тихое значение по умолчанию.
namespace fdm::wp {

inline constexpr std::string_view kProtocol = "rotonyx/world";
inline constexpr std::string_view kEntityFormat = "rotonyx/entity";
// Версия 2 (мир v3, урок 101): мир кусками от сервера, физика тел на сервере. Всё новое — новые сообщения и
// необязательные поля, поэтому сервер v2 принимает участников v1 (они просто не просят чанков).
inline constexpr int kVersion = 2;
inline constexpr int kMinVersion = 1;
inline constexpr std::uint16_t kPoseVersion = 1;   // у кадра поз своя версия: он не менялся
inline constexpr std::uint16_t kDefaultPort = 9110;

using json = nlohmann::json;
using EntityId = std::uint32_t;       // 0 — «нет объекта» (режим наблюдателя)
using ParticipantId = std::uint64_t;
using Vec3d = std::array<double, 3>;
using Quat = std::array<double, 4>;   // w, x, y, z: тело FRD -> NED

// Ошибка протокола: code — один из кодов раздела 3 (bad_message, limit, bad_pose …), его же получит отправитель.
struct ProtocolError : std::runtime_error {
    std::string code;
    ProtocolError(std::string c, const std::string& what) : std::runtime_error(what), code(std::move(c)) {}
};

enum class Role { publisher, viewer, physics, observer };
std::string_view role_name(Role r);

struct Limits {
    std::uint32_t max_entities = 10000;
    std::uint32_t max_message_bytes = 4u << 20;  // 4 МБ
    std::uint32_t max_joints = 64;               // на объект
    std::uint32_t max_cameras = 16;              // на объект
    double max_pose_rate_hz = 120.0;
};

struct GeoOrigin {
    double lat = 0.0, lon = 0.0;  // градусы
    double alt = 0.0;             // м над уровнем моря
};

struct Weather {
    double qnh_hpa = 1013.25, temperature_c = 15.0;
    double wind_mps = 0.0, wind_from_deg = 0.0;  // средний ветер на 10 м над землёй
    double turbulence = 0.0;                     // уровень; порывы каждая физика считает сама
};

// Откуда данные мира и на каких условиях (v2): вьюер обязан показывать text.
struct Credit {
    std::string layer;              // elevation, landcover, map, buildings, power …
    std::string text;               // «© OpenStreetMap contributors»
    std::string license;            // ODbL-1.0, CC-BY-4.0 …
};

// Сетка чанков сессии (v2, раздел 4 world-v3.md): углы на кратных size_m от начала сессии, ключ (уровень, i север, j восток).
struct ChunkGrid {
    double size_m = 1000.0;         // уровень 0: всё, что есть
    double far_size_m = 4000.0;     // уровень 1: грубый рельеф и классы для горизонта
};

struct Spawn {                      // где стоит вьюер, пока его сценарий не увёл камеру
    double n = 0.0, e = 0.0;        // м NED от начала сессии
    double agl_m = 2.0;             // м над землёй (высоту земли вьюер знает из чанка)
    double yaw_deg = 0.0;           // куда смотрит, от севера по часовой
};

enum class PhysicsMode { static_, server, owner };  // кто двигает объект (раздел 4.3 протокола)
std::string_view physics_name(PhysicsMode m);

struct SessionInfo {
    std::string id;
    GeoOrigin origin;
    double time = 0.0;              // с сессии
    std::uint64_t world_seed = 0;   // расстановка и движение (деревья, дома, трафик)
    std::string data_version;       // набор открытых данных: тот же сид + та же версия = тот же мир
    Weather weather;
    // v2:
    Spawn spawn;
    ChunkGrid chunks;
    std::vector<Credit> credits;
};

struct Hello {
    std::string name;
    std::vector<Role> roles;
    int version = kVersion;
    PhysicsMode physics = PhysicsMode::owner;  // v2: режим объектов, которые не сказали свой
};

struct Welcome {
    ParticipantId participant = 0;
    SessionInfo session;
    Limits limits;
};

struct Pose {
    Vec3d pos{};                  // м NED от начала сессии
    Quat quat{1.0, 0.0, 0.0, 0.0};
};

struct Joint {
    enum class Type { fixed, hinge, slider, spin };  // значение: —, угол рад, м, скорость рад/с
    Type type = Type::fixed;
    Vec3d axis{0.0, 0.0, 1.0};
};

struct Model {
    enum class Kind { none, gltf, primitive, parts }; // none — невидимый объект (например, только камера)
    Kind kind = Kind::none;
    std::string gltf;             // URL или asset:<sha256>
    std::string shape;            // primitive: box, sphere, cylinder, capsule
    Vec3d size{1.0, 1.0, 1.0};
    std::string color = "#808080";
    json parts = json::array();   // части rotonyx/aircraft
    json library;                 // parts: где взять меши {local_path, url}; null — нет
};

struct Node {
    std::string name, parent;     // parent пусто — корень объекта
    Vec3d pos{};
    Quat quat{1.0, 0.0, 0.0, 0.0};
    Joint joint;
    Model model;                  // своя модель узла (урок 96); none — просто рамка
};

struct Effect {
    std::string type;             // lens, interference, thermal, night, noise …
    json params = json::object(); // всё, кроме type
};

struct Camera {
    std::string name, node;       // node пусто — корень
    Vec3d pos{};
    Quat quat{1.0, 0.0, 0.0, 0.0};// камера смотрит вдоль +X (FRD)
    double fov_deg = 60.0;        // по вертикали
    double near = 0.05, far = 0.0;// м; far 0 — как решит вьюер
    std::vector<Effect> effects;
    bool capture_mouse = false;   // вид из этой камеры забирает мышь (как в шутерах), её движение — хозяину (урок 96)
};

struct InputBinding {
    std::string action, label;
    std::string key;              // ровно одно из key / axis
    std::string axis;
};

// Кто двигает объект и как он отскакивает (v2). Нет поля — режим из hello участника.
struct Physics {
    PhysicsMode mode = PhysicsMode::owner;
    double friction = 0.6;        // Кулон, μ
    double restitution = 0.2;     // 0 — не отскакивает … 1 — упруго
};

struct EntitySpec {
    std::string name, kind;
    std::optional<std::string> label; // подпись над объектом во вьюере (урок 96); нет — имя, "" — без подписи
    Model model;
    std::vector<Node> nodes;
    std::vector<Camera> cameras;
    std::vector<InputBinding> inputs;
    json solid;                   // формат solids ссылки для игр; null — не твёрдый
    std::optional<Pose> pose;
    bool persist = false;
    std::optional<Physics> physics;   // v2; server требует solid с convexes и mass_kg
    std::size_t joint_count() const;  // узлы с суставом (не fixed) — столько значений в кадре поз
};

// Элемент spawn: полное описание или копия шаблона.
struct SpawnItem {
    std::optional<EntitySpec> spec;
    std::string template_name, name;
    std::optional<Pose> pose;
};

struct InputEvent {
    enum class State { press, release, repeat };
    EntityId entity_id = 0;
    ParticipantId viewer = 0;
    std::string action, key, axis;  // ровно одно
    State state = State::press;
    double value = 0.0;
};

// Конверт любого текстового сообщения: тип, номер запроса, номер ответа, всё сообщение.
struct Envelope {
    std::string type;
    std::optional<std::uint64_t> id, re;
    json body;
};

Envelope parse_message(std::string_view text, const Limits& limits = {});
json error_message(std::string_view code, std::string_view message, std::optional<std::uint64_t> re = std::nullopt);
json result_message(std::uint64_t re, json fields = json::object());

Hello hello_from_json(const json& j);
json to_json(const Hello& h);
Welcome welcome_from_json(const json& j);
json to_json(const Welcome& w, std::optional<std::uint64_t> re = std::nullopt);
EntitySpec entity_from_json(const json& j, const Limits& limits = {});
json to_json(const EntitySpec& e);
SpawnItem spawn_item_from_json(const json& j, const Limits& limits = {});
InputEvent input_from_json(const json& j);
json to_json(const InputEvent& e);
Pose pose_from_json(const json& j);
json to_json(const Pose& p);

// Помехи на картинке камеры (урок 98) — эффект камеры "interference". Камера объявляет его в своём стеке effects
// (у камеры без него помех не бывает: оператор в машине, обычная камера), уровень меняет владелец объекта сообщением
// effect (он знает свой радиолинк), вьюер только рисует. Неверные значения — bad_message, не «как-нибудь».
struct Interference {
    enum class Signal { analog, digital };  // аналог: снег и срыв строк; цифра: картинка рассыпается блоками
    double level = 0.0;                     // 0 — чистая картинка … 1 — картинки нет
    Signal signal = Signal::analog;
};
// Параметры эффекта (всё, кроме type): {level?, signal?}; чего нет — из base.
Interference interference_from_json(const json& params, const Interference& base = {});
json to_json(const Interference& v);  // {level, signal} — без type

// Двоичный кадр поз (раздел 6): позы многих объектов одного владельца в один момент.
inline constexpr std::uint32_t kPoseMagic = 0x50575452;  // 'RTWP' в little-endian
inline constexpr std::size_t kPoseHeaderBytes = 16;
struct PoseEntry {
    EntityId entity_id = 0;
    Pose pose;
    std::optional<std::array<float, 3>> vel;   // м/с NED
    std::optional<std::array<float, 3>> rate;  // рад/с FRD
    std::vector<float> joints;
};
struct PoseFrame {
    double time = 0.0;
    std::vector<PoseEntry> entries;
};
std::string encode_pose_frame(const PoseFrame& f);
PoseFrame decode_pose_frame(std::string_view bytes, const Limits& limits = {});

// ---- v2: мир кусками (раздел 9 протокола) ----

// Где участнику нужен мир: камера вьюера (физику сервер берёт из поз её объектов сам).
struct Interest {
    Vec3d pos{};                  // м NED
    double radius = 2000.0;       // м: чанки уровня 0
    double far_radius = 0.0;      // м: чанки уровня 1 (0 — не нужны)
};
Interest interest_from_json(const json& j);
json to_json(const Interest& v);

struct ChunkKey {
    std::uint8_t level = 0;       // 0 — 1 км, 1 — 4 км (размеры — ChunkGrid сессии)
    std::int32_t i = 0, j = 0;    // номер по северу и востоку: чанк от (i·size, j·size) до ((i+1)·size, (j+1)·size)
    auto operator<=>(const ChunkKey&) const = default;
};
using ChunkHash = std::array<std::uint8_t, 16>;  // содержимое чанка; одинаковый хеш — одинаковые байты
std::string hash_hex(const ChunkHash& h);
ChunkHash hash_from_hex(std::string_view hex);   // bad_message, если не 32 шестнадцатеричных знака

// Сервер -> участник: какие чанки есть вокруг области интереса и их хеши. Участник берёт из своего кэша, что есть,
// остальное просит want.
struct ChunkIndex {
    struct Item { ChunkKey key; ChunkHash hash{}; std::uint32_t bytes = 0; };
    std::vector<Item> chunks;
};
ChunkIndex chunk_index_from_json(const json& j);
json to_json(const ChunkIndex& v);

struct Want {                     // участник -> сервер: пришли эти чанки (≤ 256 за раз)
    std::vector<ChunkHash> hashes;
};
inline constexpr std::size_t kMaxWant = 256;
Want want_from_json(const json& j);
json to_json(const Want& v);

// Двоичный кадр чанка 'RTWC': ключ, хеш, разделы. Содержимое разделов протокол не разбирает (их формат —
// world-v3.md / docs/world-data.md, разбор — fdm_world): так библиотека протокола остаётся без движка и без zlib.
inline constexpr std::uint32_t kChunkMagic = 0x43575452;  // 'RTWC'
inline constexpr std::uint16_t kChunkVersion = 1;
inline constexpr std::size_t kChunkHeaderBytes = 40;
constexpr std::uint32_t fourcc(const char (&s)[5]) {
    return static_cast<std::uint32_t>(static_cast<unsigned char>(s[0])) |
           static_cast<std::uint32_t>(static_cast<unsigned char>(s[1])) << 8 |
           static_cast<std::uint32_t>(static_cast<unsigned char>(s[2])) << 16 |
           static_cast<std::uint32_t>(static_cast<unsigned char>(s[3])) << 24;
}
struct ChunkSection {
    std::uint32_t tag = 0;        // fourcc: 'HGT ', 'CLS ', 'LINE', 'AREA', 'BLDG', 'HOUS', 'PROP', 'POWR', 'STRC'
    std::uint16_t flags = 0;      // бит 0: deflate (zlib)
    std::uint16_t format = 1;     // версия раздела
    std::string bytes;
};
struct Chunk {
    ChunkKey key;
    ChunkHash hash{};
    std::uint64_t world_seed = 0;
    std::vector<ChunkSection> sections;
    const ChunkSection* find(std::uint32_t tag) const;
};
std::string encode_chunk(const Chunk& c);
Chunk decode_chunk(std::string_view bytes, const Limits& limits = {});

// ---- v2: физика тел на сервере (раздел 4.3 протокола) ----

// Владелец -> сервер, только для объектов в режиме server. Сила держится hold_s секунд (или до следующей force).
struct Force {
    EntityId entity_id = 0;
    Vec3d force{};                // Н, NED
    Vec3d torque{};               // Н·м, NED
    std::optional<Vec3d> at;      // точка приложения, м NED; нет — центр масс
    double hold_s = 0.1;          // 0 < hold_s ≤ 5
};
Force force_from_json(const json& j);
json to_json(const Force& v);

struct Impulse {
    EntityId entity_id = 0;
    Vec3d impulse{};              // Н·с, NED
    std::optional<Vec3d> at;
};
Impulse impulse_from_json(const json& j);
json to_json(const Impulse& v);

struct Velocity {                 // задать скорость: «поставить на ход», «остановить»
    EntityId entity_id = 0;
    std::optional<Vec3d> vel;     // м/с NED
    std::optional<Vec3d> rate;    // рад/с, тело FRD
};
Velocity velocity_from_json(const json& j);
json to_json(const Velocity& v);

// Сервер -> владелец объекта в режиме owner: во что он ударился и с какой силой (решает владелец).
struct Contact {
    EntityId entity_id = 0;       // ваш объект
    EntityId other = 0;           // 0 — мир
    std::string kind;             // ground, building, house, tree, prop, entity
    Vec3d impulse{};              // Н·с, NED, на ваш объект
    Vec3d at{};                   // м NED
    double time = 0.0;            // с сессии
};
Contact contact_from_json(const json& j);
json to_json(const Contact& v);

}  // namespace fdm::wp
