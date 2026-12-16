#pragma once

#include <array>
#include <cstdint>
#include <optional>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

#include <nlohmann/json.hpp>

// Rotonyx World protocol (docs/protocol.md): how participants (viewers, physics, scripts) talk to a world server.
// This library is the shared contract of all sides: server, viewer, the flight engine's driver, the Python SDK. So it
// knows no engine and no world code — only JSON and bytes. Everything that comes from the network is checked strictly:
// a wrong message is a ProtocolError with the protocol's error code, never a silent default.
namespace fdm::wp {

inline constexpr std::string_view kProtocol = "rotonyx/world";
inline constexpr std::string_view kEntityFormat = "rotonyx/entity";
// Version 2: the world in chunks from the server, bodies moved by the server. Everything new is new messages and
// optional fields, so a version 2 server accepts version 1 participants (they simply never ask for chunks).
inline constexpr int kVersion = 2;
inline constexpr int kMinVersion = 1;
inline constexpr std::uint16_t kPoseVersion = 1;   // pose frames have their own version: the frame did not change
inline constexpr std::uint16_t kDefaultPort = 9110;

using json = nlohmann::json;
using EntityId = std::uint32_t;       // 0 = no entity (observer mode)
using ParticipantId = std::uint64_t;
using Vec3d = std::array<double, 3>;
using Quat = std::array<double, 4>;   // w, x, y, z: body FRD -> NED

// Protocol error: code is one of the codes of section 3 (bad_message, limit, bad_pose …); the sender gets the same code.
struct ProtocolError : std::runtime_error {
    std::string code;
    ProtocolError(std::string c, const std::string& what) : std::runtime_error(what), code(std::move(c)) {}
};

enum class Role { publisher, viewer, physics, observer };
std::string_view role_name(Role r);

struct Limits {
    std::uint32_t max_entities = 10000;
    std::uint32_t max_message_bytes = 4u << 20;  // 4 MB
    std::uint32_t max_joints = 64;               // per entity
    std::uint32_t max_cameras = 16;              // per entity
    double max_pose_rate_hz = 120.0;
};

struct GeoOrigin {
    double lat = 0.0, lon = 0.0;  // degrees
    double alt = 0.0;             // m above sea level
};

struct Weather {
    double qnh_hpa = 1013.25, temperature_c = 15.0;
    double wind_mps = 0.0, wind_from_deg = 0.0;  // mean wind 10 m above the ground
    double turbulence = 0.0;                     // level; gusts are computed by each physics participant itself
};

// Where the world's data comes from and on what terms (v2): a viewer must show text.
struct Credit {
    std::string layer;              // elevation, landcover, map, buildings, power …
    std::string text;               // «© OpenStreetMap contributors»
    std::string license;            // ODbL-1.0, CC-BY-4.0 …
};

// The session's chunk grid (v2): corners on multiples of size_m from the session origin, key (level, i north, j east).
struct ChunkGrid {
    double size_m = 1000.0;         // level 0: everything
    double far_size_m = 4000.0;     // level 1: coarse terrain and classes for the horizon
};

struct Spawn {                      // where a viewer stands until its script moves the camera
    double n = 0.0, e = 0.0;        // m NED from the session origin
    double agl_m = 2.0;             // m above the ground (the viewer knows the ground from the chunk)
    double yaw_deg = 0.0;           // heading, from north clockwise
};

enum class PhysicsMode { static_, server, owner };  // who moves an entity (protocol section 10)
std::string_view physics_name(PhysicsMode m);

struct SessionInfo {
    std::string id;
    GeoOrigin origin;
    double time = 0.0;              // session s
    std::uint64_t world_seed = 0;   // placement and motion (trees, houses, traffic)
    std::string data_version;       // open data set: same seed + same version = same world
    Weather weather;
    // v2:
    Spawn spawn;
    ChunkGrid chunks;
    std::vector<Credit> credits;
    // Time control (protocol 8.1). New fields go at the end: code that lists the fields in order keeps compiling.
    double rate = 1.0;              // session seconds per real second
    bool paused = false;            // session time stands still
};

struct Hello {
    std::string name;
    std::vector<Role> roles;
    int version = kVersion;
    PhysicsMode physics = PhysicsMode::owner;  // v2: mode of entities that do not name their own
};

struct Welcome {
    ParticipantId participant = 0;
    SessionInfo session;
    Limits limits;
};

struct Pose {
    Vec3d pos{};                  // m NED from the session origin
    Quat quat{1.0, 0.0, 0.0, 0.0};
};

struct Joint {
    enum class Type { fixed, hinge, slider, spin };  // value: —, angle rad, m, rate rad/s
    Type type = Type::fixed;
    Vec3d axis{0.0, 0.0, 1.0};
};

struct Model {
    enum class Kind { none, gltf, primitive, parts }; // none = an invisible entity (e.g. only a camera)
    Kind kind = Kind::none;
    std::string gltf;             // URL or asset:<sha256>
    std::string shape;            // primitive: box, sphere, cylinder, capsule
    Vec3d size{1.0, 1.0, 1.0};
    std::string color = "#808080";
    json parts = json::array();   // rotonyx/aircraft parts
    json library;                 // parts: where the meshes are {local_path, url}; null = none
};

struct Node {
    std::string name, parent;     // empty parent = the entity root
    Vec3d pos{};
    Quat quat{1.0, 0.0, 0.0, 0.0};
    Joint joint;
    Model model;                  // the node's own model; none = just a frame
};

struct Effect {
    std::string type;             // lens, interference, thermal, night, noise …
    json params = json::object(); // everything except type
};

struct Camera {
    std::string name, node;       // empty node = the root
    Vec3d pos{};
    Quat quat{1.0, 0.0, 0.0, 0.0};// the camera looks along +X (FRD)
    double fov_deg = 60.0;        // vertical
    double near = 0.05, far = 0.0;// m; far 0 = up to the viewer
    std::vector<Effect> effects;
    bool capture_mouse = false;   // looking through it takes the mouse (like a shooter); its movement goes to the owner
};

struct InputBinding {
    std::string action, label;
    std::string key;              // exactly one of key / axis
    std::string axis;
};

// A wheeled vehicle the server drives (v2): the owner sends drive, the server does the wheels on the ground and the
// world (suspension, tyres, engine, brakes, steering).
struct Wheel {
    Vec3d pos{};                  // the top of its suspension, m in the entity's axes (FRD)
    double radius = 0.33, width = 0.22;   // m
    bool steer = false;           // turns with steer
    bool drive = true;            // the engine turns it
    bool handbrake = false;       // the handbrake holds it
    // Joint nodes of the entity the server moves with this wheel (names; empty = none): a slider — how far the wheel
    // hangs below the top of its suspension, m; a hinge — its steering angle, rad (+ = right, about the down axis);
    // a spin — its rolling rate, rad/s (+ = forward: give the node the axis (0, −1, 0)).
    std::string travel_joint, steer_joint, spin_joint;
};
struct Vehicle {
    std::vector<Wheel> wheels;    // 2 … 8
    double travel_m = 0.25;       // suspension travel
    double spring_hz = 1.5;       // suspension frequency
    double damping = 0.5;         // 0 … 1
    double engine_nm = 400.0;     // the engine's top torque
    double rpm_max = 6000.0;
    double brake_nm = 1500.0, handbrake_nm = 4000.0;   // per wheel
    double steer_max_deg = 35.0;
};

// Who moves the entity and how it bounces (v2). No field: the mode from the participant's hello.
struct Physics {
    PhysicsMode mode = PhysicsMode::owner;
    double friction = 0.6;        // Coulomb, μ
    double restitution = 0.2;     // 0 = no bounce … 1 = elastic
    std::optional<Vehicle> vehicle;   // server mode only: a wheeled vehicle
};

struct EntitySpec {
    std::string name, kind;
    std::optional<std::string> label; // label over the entity in viewers; none = the name, "" = no label
    Model model;
    std::vector<Node> nodes;
    std::vector<Camera> cameras;
    std::vector<InputBinding> inputs;
    json solid;                   // the solids shape format; null = not solid
    std::optional<Pose> pose;
    bool persist = false;
    std::optional<Physics> physics;   // v2; server needs a solid with convexes and mass_kg
    std::size_t joint_count() const;  // nodes with a joint (not fixed) = values in a pose frame
};

// A spawn item: a full description or a template copy.
struct SpawnItem {
    std::optional<EntitySpec> spec;
    std::string template_name, name;
    std::optional<Pose> pose;
};

struct InputEvent {
    enum class State { press, release, repeat };
    EntityId entity_id = 0;
    ParticipantId viewer = 0;
    std::string action, key, axis;  // exactly one
    State state = State::press;
    double value = 0.0;
};

// Envelope of any text message: type, request id, answer id, the whole message.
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

// Picture noise of a camera — camera effect "interference". A camera declares it in its effects stack (a camera
// without it never gets noise: a driver's view, a CCTV camera); the entity's owner sets the level with the effect
// message (it knows its radio link); the viewer only draws. Bad values are bad_message, never "somehow".
struct Interference {
    enum class Signal { analog, digital };  // analog: snow and torn lines; digital: the picture breaks into blocks
    double level = 0.0;                     // 0 = clean picture … 1 = no picture
    Signal signal = Signal::analog;
};
// Effect parameters (everything except type): {level?, signal?}; missing ones come from base.
Interference interference_from_json(const json& params, const Interference& base = {});
json to_json(const Interference& v);  // {level, signal} without type

// Binary pose frame (section 6): poses of many entities of one owner at one moment.
inline constexpr std::uint32_t kPoseMagic = 0x50575452;  // 'RTWP' in little-endian
inline constexpr std::size_t kPoseHeaderBytes = 16;
struct PoseEntry {
    EntityId entity_id = 0;
    Pose pose;
    std::optional<std::array<float, 3>> vel;   // m/s NED
    std::optional<std::array<float, 3>> rate;  // rad/s FRD
    std::vector<float> joints;
};
struct PoseFrame {
    double time = 0.0;
    std::vector<PoseEntry> entries;
};
std::string encode_pose_frame(const PoseFrame& f);
PoseFrame decode_pose_frame(std::string_view bytes, const Limits& limits = {});

// ---- v2: the world in chunks (protocol section 9) ----

// Where a participant needs the world: a viewer's camera (physics participants are followed by their entities' poses).
struct Interest {
    Vec3d pos{};                  // m NED
    double radius = 2000.0;       // m: level 0 chunks
    double far_radius = 0.0;      // m: level 1 chunks (0 = not needed)
};
Interest interest_from_json(const json& j);
json to_json(const Interest& v);

struct ChunkKey {
    std::uint8_t level = 0;       // 0 = 1 km, 1 = 4 km (sizes from the session's ChunkGrid)
    std::int32_t i = 0, j = 0;    // north and east index: the chunk spans (i·size, j·size) to ((i+1)·size, (j+1)·size)
    auto operator<=>(const ChunkKey&) const = default;
};
using ChunkHash = std::array<std::uint8_t, 16>;  // chunk content; equal hash = equal bytes
std::string hash_hex(const ChunkHash& h);
ChunkHash hash_from_hex(std::string_view hex);   // bad_message unless 32 hex digits

// Server -> participant: the chunks around the interest and their hashes. The participant takes what its cache has
// and asks for the rest with want.
struct ChunkIndex {
    struct Item { ChunkKey key; ChunkHash hash{}; std::uint32_t bytes = 0; };
    std::vector<Item> chunks;
};
ChunkIndex chunk_index_from_json(const json& j);
json to_json(const ChunkIndex& v);

struct Want {                     // participant -> server: send these chunks (≤ 256 at a time)
    std::vector<ChunkHash> hashes;
};
inline constexpr std::size_t kMaxWant = 256;
Want want_from_json(const json& j);
json to_json(const Want& v);

// Binary chunk frame 'RTWC': key, hash, sections. The protocol does not parse section contents (their layouts are
// in docs/protocol.md, parsed by the world code): so this library stays free of engine code and zlib.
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
    std::uint16_t flags = 0;      // bit 0: deflate (zlib)
    std::uint16_t format = 1;     // section layout version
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

// ---- v2: bodies the server moves (protocol section 10) ----

// Owner -> server, only for entities in server mode. A force holds for hold_s seconds (or until the next force).
struct Force {
    EntityId entity_id = 0;
    Vec3d force{};                // N, NED
    Vec3d torque{};               // N·m, NED
    std::optional<Vec3d> at;      // point of application, m NED; none = centre of mass
    double hold_s = 0.1;          // 0 < hold_s ≤ 5
};
Force force_from_json(const json& j);
json to_json(const Force& v);

struct Impulse {
    EntityId entity_id = 0;
    Vec3d impulse{};              // N·s, NED
    std::optional<Vec3d> at;
};
Impulse impulse_from_json(const json& j);
json to_json(const Impulse& v);

struct Velocity {                 // set the velocity: "get it moving", "stop it"
    EntityId entity_id = 0;
    std::optional<Vec3d> vel;     // m/s NED
    std::optional<Vec3d> rate;    // rad/s, body FRD
};
Velocity velocity_from_json(const json& j);
json to_json(const Velocity& v);

// Server -> owner of an owner-mode entity: what it hit and how hard (the owner decides what follows).
struct Contact {
    EntityId entity_id = 0;       // your entity
    EntityId other = 0;           // 0 = the world
    std::string kind;             // ground, building, house, tree, prop, entity
    Vec3d impulse{};              // N·s, NED, on your entity
    Vec3d at{};                   // m NED
    double time = 0.0;            // session s
};
Contact contact_from_json(const json& j);
json to_json(const Contact& v);

// Owner -> server: the driver's controls of a server-driven vehicle (held until the next drive).
struct Drive {
    EntityId entity_id = 0;
    double throttle = 0.0;        // −1 … 1 (below 0: reverse)
    double steer = 0.0;           // −1 … 1 (+ = right)
    double brake = 0.0;           // 0 … 1
    double handbrake = 0.0;       // 0 … 1
};
Drive drive_from_json(const json& j);
json to_json(const Drive& v);

}  // namespace fdm::wp
