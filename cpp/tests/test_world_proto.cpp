#include <catch2/catch_test_macros.hpp>
#include <cmath>
#include <limits>
#include <string>

#include "fdm/world/proto/Canvas.h"
#include "fdm/world/proto/WorldProtocol.h"

using namespace fdm::wp;

namespace {

// Protocol error code a call ended with; empty = no error.
template <typename F>
std::string code_of(F&& f) {
    try {
        f();
    } catch (const ProtocolError& e) {
        return e.code;
    }
    return {};
}

const char* kTank = R"({
  "name": "T-1", "kind": "vehicle",
  "model": {"gltf": "https://example.org/tank.glb"},
  "nodes": [
    {"name": "turret", "pos": [0, 0, -1.8], "joint": {"type": "hinge", "axis": [0, 0, 1]}},
    {"name": "gun", "parent": "turret", "pos": [1.5, 0, -0.3], "joint": {"type": "hinge", "axis": [0, 1, 0]}},
    {"name": "hatch", "parent": "turret"}
  ],
  "cameras": [
    {"name": "gunner", "node": "gun", "pos": [0.4, 0, -0.2], "fov_deg": 25, "effects": [{"type": "thermal", "palette": "white_hot"}]},
    {"name": "driver", "pos": [2.0, -0.5, -1.0], "fov_deg": 70}
  ],
  "inputs": [
    {"action": "fire", "label": "Fire", "key": "Space"},
    {"action": "turret", "axis": "mouse_x"}
  ],
  "solid": {"convex": [[[-3, -1.6, -2.4], [3, 1.6, 0]]]},
  "pose": {"pos": [120, -40, 0], "quat": [1, 0, 0, 0]}
})";

}  // namespace

TEST_CASE("world protocol: an entity description survives a round trip", "[world][proto]") {
    const EntitySpec e = entity_from_json(json::parse(kTank));
    CHECK(e.name == "T-1");
    CHECK(e.model.kind == Model::Kind::gltf);
    REQUIRE(e.nodes.size() == 3);
    CHECK(e.joint_count() == 2);  // hatch is fixed: takes no place in a pose frame
    REQUIRE(e.cameras.size() == 2);
    CHECK(e.cameras[0].node == "gun");
    REQUIRE(e.cameras[0].effects.size() == 1);
    CHECK(e.cameras[0].effects[0].params["palette"] == "white_hot");
    CHECK(e.inputs[1].label == "turret");  // default label = the action name
    REQUIRE(e.pose);
    CHECK(e.pose->pos[0] == 120.0);

    const EntitySpec again = entity_from_json(to_json(e));
    CHECK(to_json(again) == to_json(e));
}

TEST_CASE("world protocol: bad entities are refused with a code, never half-read", "[world][proto]") {
    const auto with = [](const char* key, json value) {
        json j = json::parse(kTank);
        j[key] = std::move(value);
        return j;
    };
    CHECK(code_of([&] { entity_from_json(with("name", "")); }) == "bad_message");
    CHECK(code_of([&] { entity_from_json(with("model", {{"gltf", "a.glb"}, {"primitive", {{"shape", "box"}}}})); }) == "bad_message");
    CHECK(code_of([&] { entity_from_json(with("model", {{"primitive", {{"shape", "cone"}}}})); }) == "bad_message");
    // A parent must be declared earlier: the node tree is built in one pass.
    CHECK(code_of([&] { entity_from_json(with("nodes", json::parse(R"([{"name":"a","parent":"b"},{"name":"b"}])"))); }) == "bad_message");
    CHECK(code_of([&] { entity_from_json(with("nodes", json::parse(R"([{"name":"a","quat":[2,0,0,0]}])"))); }) == "bad_message");
    CHECK(code_of([&] { entity_from_json(with("cameras", json::parse(R"([{"name":"c","node":"nowhere"}])"))); }) == "bad_message");
    CHECK(code_of([&] { entity_from_json(with("cameras", json::parse(R"([{"name":"c","fov_deg":200}])"))); }) == "bad_message");
    CHECK(code_of([&] { entity_from_json(with("inputs", json::parse(R"([{"action":"x","key":"A","axis":"mouse_x"}])"))); }) == "bad_message");
    CHECK(code_of([&] { entity_from_json(with("pose", {{"pos", {1.0, std::numeric_limits<double>::infinity(), 0.0}}})); }) == "bad_message");

    Limits tight;
    tight.max_cameras = 1;
    CHECK(code_of([&] { entity_from_json(json::parse(kTank), tight); }) == "limit");
    tight = {};
    tight.max_joints = 1;
    CHECK(code_of([&] { entity_from_json(json::parse(kTank), tight); }) == "limit");
}

TEST_CASE("world protocol: spawn takes a full description or a template copy", "[world][proto]") {
    const SpawnItem full = spawn_item_from_json(json::parse(kTank));
    CHECK(full.spec);
    const SpawnItem copy = spawn_item_from_json(json::parse(R"({"template":"tank","name":"T-7","pose":{"pos":[5,6,0]}})"));
    CHECK_FALSE(copy.spec);
    CHECK(copy.template_name == "tank");
    CHECK(copy.name == "T-7");
    REQUIRE(copy.pose);
    CHECK(copy.pose->pos[1] == 6.0);
    CHECK(code_of([] { spawn_item_from_json(json::parse(R"({"template":"tank"})")); }) == "bad_message");
}

TEST_CASE("world protocol: hello, welcome and the message envelope", "[world][proto]") {
    Hello h;
    h.name = "tank script";
    h.roles = {Role::publisher, Role::physics};
    const Hello back = hello_from_json(to_json(h));
    CHECK(back.name == "tank script");
    CHECK(back.roles == h.roles);

    json old = to_json(h);
    old["version"] = 3;
    CHECK(code_of([&] { hello_from_json(old); }) == "unsupported_version");
    old["version"] = 1;                                 // a v1 participant joins a v2 server as before
    CHECK(hello_from_json(old).version == 1);
    old = to_json(h);
    old["protocol"] = "something/else";
    CHECK(code_of([&] { hello_from_json(old); }) == "unsupported_version");

    Welcome w;
    w.participant = 7;
    w.session = {"s-1", {47.3977, 8.5456, 488.0}, 12.5, 20261204, "osm-2026-11", {1009.0, 4.0, 6.0, 270.0, 1.0}, {}, {}, {}};
    const json jw = to_json(w, 1);
    CHECK(jw["re"] == 1);
    const Welcome wb = welcome_from_json(jw);
    CHECK(wb.participant == 7);
    CHECK(wb.session.world_seed == 20261204);
    CHECK(wb.session.weather.wind_from_deg == 270.0);
    CHECK(wb.limits.max_joints == w.limits.max_joints);

    const Envelope e = parse_message(R"({"type":"spawn","id":42,"entities":[]})");
    CHECK(e.type == "spawn");
    CHECK(e.id == 42u);
    CHECK_FALSE(e.re);
    CHECK(code_of([] { parse_message("not json"); }) == "bad_message");
    CHECK(code_of([] { parse_message(R"([1,2])"); }) == "bad_message");
    CHECK(code_of([] { parse_message(R"({"id":1})"); }) == "bad_message");
    Limits small;
    small.max_message_bytes = 10;
    CHECK(code_of([&] { parse_message(R"({"type":"ping","t":1})", small); }) == "limit");

    const json err = error_message("not_owner", "T-1 belongs to participant 3", 5);
    CHECK(err["type"] == "error");
    CHECK(err["re"] == 5);
    CHECK(result_message(9, {{"entity_ids", {1, 2}}})["re"] == 9);
}

TEST_CASE("world protocol: input events name exactly one action, key or axis", "[world][proto]") {
    InputEvent e;
    e.entity_id = 12;
    e.viewer = 3;
    e.action = "fire";
    e.state = InputEvent::State::release;
    const InputEvent back = input_from_json(to_json(e));
    CHECK(back.entity_id == 12u);
    CHECK(back.action == "fire");
    CHECK(back.state == InputEvent::State::release);
    CHECK(code_of([] { input_from_json(json::parse(R"({"entity_id":1,"action":"a","key":"A"})")); }) == "bad_message");
    CHECK(code_of([] { input_from_json(json::parse(R"({"entity_id":1,"key":"A","state":"hold"})")); }) == "bad_message");
}

TEST_CASE("world protocol: pose frame bytes are frozen and round-trip", "[world][proto]") {
    PoseFrame f;
    f.time = 1.5;
    PoseEntry a;
    a.entity_id = 1;
    a.pose.pos = {10.0, -2.0, -30.0};
    a.vel = std::array<float, 3>{1.0f, 0.0f, -0.5f};
    a.joints = {0.25f, 300.0f};
    PoseEntry b;
    b.entity_id = 2;
    b.pose.quat = {0.0, 0.0, 0.0, 1.0};
    f.entries = {a, b};

    const std::string bytes = encode_pose_frame(f);
    // Header 16 + entry a (8 + 24 + 16 + 12 + 8) + entry b (8 + 24 + 16).
    CHECK(bytes.size() == 16u + 68u + 48u);
    // The layout is part of the protocol: magic 'RTWP', version 1, 2 entries, time 1.5 (double LE).
    const std::string head = bytes.substr(0, 16);
    CHECK(head == std::string("RTWP\x01\x00\x02\x00\x00\x00\x00\x00\x00\x00\xF8\x3F", 16));
    CHECK(static_cast<unsigned char>(bytes[16 + 4]) == 1);  // a's flags: velocity present
    CHECK(static_cast<unsigned char>(bytes[16 + 6]) == 2);  // a: two joint values

    const PoseFrame back = decode_pose_frame(bytes);
    CHECK(back.time == 1.5);
    REQUIRE(back.entries.size() == 2);
    CHECK(back.entries[0].pose.pos[2] == -30.0);
    REQUIRE(back.entries[0].vel);
    CHECK((*back.entries[0].vel)[2] == -0.5f);
    CHECK_FALSE(back.entries[0].rate);
    CHECK(back.entries[0].joints == a.joints);
    CHECK(back.entries[1].pose.quat[3] == 1.0);
    CHECK(encode_pose_frame(back) == bytes);
}

TEST_CASE("world protocol: broken pose frames are refused whole", "[world][proto]") {
    PoseFrame f;
    PoseEntry e;
    e.entity_id = 5;
    e.joints = {1.0f};
    f.entries = {e};
    const std::string good = encode_pose_frame(f);
    CHECK(code_of([&] { decode_pose_frame(good.substr(0, good.size() - 1)); }) == "bad_message");
    CHECK(code_of([&] { decode_pose_frame(good + "x"); }) == "bad_message");
    CHECK(code_of([&] { decode_pose_frame("XXXX" + good.substr(4)); }) == "bad_message");

    PoseFrame bad = f;
    bad.entries[0].pose.quat = {0.5, 0.0, 0.0, 0.0};  // not unit length
    CHECK(code_of([&] { decode_pose_frame(encode_pose_frame(bad)); }) == "bad_pose");
    bad = f;
    bad.entries[0].pose.pos[0] = std::nan("");
    CHECK(code_of([&] { decode_pose_frame(encode_pose_frame(bad)); }) == "bad_pose");
    bad = f;
    bad.entries[0].joints = {std::numeric_limits<float>::infinity()};
    CHECK(code_of([&] { decode_pose_frame(encode_pose_frame(bad)); }) == "bad_pose");

    Limits tight;
    tight.max_joints = 0;
    CHECK(code_of([&] { decode_pose_frame(good, tight); }) == "limit");
}

TEST_CASE("world protocol: a node may carry its own model (a car built of primitives)", "[world][proto]") {
    const json car = json::parse(R"({"name": "car", "nodes": [
        {"name": "body", "pos": [0, 0, -0.6], "model": {"primitive": {"shape": "box", "size": [3.8, 1.7, 0.6], "color": "#c0392b"}}},
        {"name": "steer_fl", "pos": [1.3, -0.8, -0.35], "joint": {"type": "hinge", "axis": [0, 0, 1]}},
        {"name": "wheel_fl", "parent": "steer_fl", "joint": {"type": "spin", "axis": [0, 1, 0]},
         "model": {"primitive": {"shape": "cylinder", "size": [0.7, 0.7, 0.25]}}},
        {"name": "logo", "model": {"gltf": "file:///tmp/logo.glb"}}]})");
    const EntitySpec e = entity_from_json(car);
    CHECK(e.model.kind == Model::Kind::none);
    REQUIRE(e.nodes.size() == 4);
    CHECK(e.nodes[0].model.kind == Model::Kind::primitive);
    CHECK(e.nodes[0].model.color == "#c0392b");
    CHECK(e.nodes[1].model.kind == Model::Kind::none);
    CHECK(e.nodes[2].model.shape == "cylinder");
    CHECK(e.nodes[3].model.gltf == "file:///tmp/logo.glb");
    CHECK(e.joint_count() == 2);
    CHECK(to_json(entity_from_json(to_json(e))) == to_json(e));
    json bad = car;
    bad["nodes"][0]["model"] = {{"primitive", {{"shape", "cone"}}}};
    CHECK_THROWS_AS(entity_from_json(bad), ProtocolError);
}

TEST_CASE("world protocol: camera interference is an effect whose level the owner sets", "[world][proto]") {
    // {level 0…1, signal analog|digital}; missing values come from the base (the camera's declaration); anything else is bad_message.
    const Interference a = interference_from_json(json{{"level", 0.25}});
    CHECK(a.level == 0.25);
    CHECK(a.signal == Interference::Signal::analog);
    const Interference d = interference_from_json(json{{"signal", "digital"}});
    CHECK(d.level == 0.0);
    const Interference mix = interference_from_json(json{{"level", 1}}, d);
    CHECK(mix.signal == Interference::Signal::digital);
    CHECK(to_json(mix) == json{{"level", 1.0}, {"signal", "digital"}});
    CHECK(interference_from_json(to_json(a)).level == 0.25);

    CHECK(code_of([] { interference_from_json(json{{"level", -0.1}}); }) == "bad_message");
    CHECK(code_of([] { interference_from_json(json{{"level", 1.01}}); }) == "bad_message");
    CHECK(code_of([] { interference_from_json(json{{"level", "high"}}); }) == "bad_message");
    CHECK(code_of([] { interference_from_json(json{{"signal", "hd"}}); }) == "bad_message");
    CHECK(code_of([] { interference_from_json(json::array()); }) == "bad_message");

    // A camera description checks the effect the same way: a bad level rejects the whole entity.
    json e = json::parse(kTank);
    e["cameras"][0]["effects"] = json::array({{{"type", "interference"}, {"level", 3}}});
    CHECK(code_of([&] { entity_from_json(e); }) == "bad_message");
    e["cameras"][0]["effects"] = json::array({{{"type", "interference"}, {"signal", "digital"}}});
    CHECK(entity_from_json(e).cameras[0].effects[0].type == "interference");
}

// ---- version 2 ----

TEST_CASE("world protocol v2: hello says the default physics, welcome the spawn, chunk grid and credits", "[world][proto]") {
    Hello h;
    h.name = "crates";
    CHECK_FALSE(to_json(h).contains("physics"));        // owner, the default, is not written: as in v1
    CHECK(hello_from_json(to_json(h)).physics == PhysicsMode::owner);
    h.physics = PhysicsMode::server;
    CHECK(to_json(h)["physics"] == "server");
    CHECK(hello_from_json(to_json(h)).physics == PhysicsMode::server);
    json bad = to_json(h);
    bad["physics"] = "magic";
    CHECK(code_of([&] { hello_from_json(bad); }) == "bad_message");

    Welcome w;
    w.session.id = "s-2";
    w.session.spawn = {120.0, -40.0, 30.0, 90.0};
    w.session.chunks = {1000.0, 4000.0};
    w.session.credits = {{"map", "© OpenStreetMap contributors", "ODbL-1.0"}, {"landcover", "ESA WorldCover", "CC-BY-4.0"}};
    const Welcome b = welcome_from_json(to_json(w));
    CHECK(b.session.spawn.n == 120.0);
    CHECK(b.session.spawn.agl_m == 30.0);
    CHECK(b.session.spawn.yaw_deg == 90.0);
    CHECK(b.session.chunks.far_size_m == 4000.0);
    REQUIRE(b.session.credits.size() == 2);
    CHECK(b.session.credits[0].license == "ODbL-1.0");

    // a v1 server's welcome (no new fields) still reads: defaults.
    json v1 = to_json(w);
    for (const char* k : {"spawn", "chunks", "credits"}) v1["session"].erase(k);
    const Welcome old = welcome_from_json(v1);
    CHECK(old.session.chunks.size_m == 1000.0);
    CHECK(old.session.spawn.agl_m == 2.0);
    CHECK(old.session.credits.empty());
}

TEST_CASE("world protocol v2: an entity says who moves it", "[world][proto]") {
    const json box = json::parse(R"({"name": "crate", "solid": {"convexes": [[[1,0,0,0.5],[-1,0,0,0.5],[0,1,0,0.5],
        [0,-1,0,0.5],[0,0,1,0.5],[0,0,-1,0.5]]], "mass_kg": 20}})");
    CHECK_FALSE(entity_from_json(box).physics);         // no field = the mode from hello

    json j = box;
    j["physics"] = "server";                            // short form
    REQUIRE(entity_from_json(j).physics);
    CHECK(entity_from_json(j).physics->mode == PhysicsMode::server);
    CHECK(entity_from_json(j).physics->friction == 0.6);

    j["physics"] = {{"mode", "server"}, {"friction", 0.3}, {"restitution", 0.5}};
    const EntitySpec e = entity_from_json(j);
    CHECK(e.physics->restitution == 0.5);
    const EntitySpec back = entity_from_json(to_json(e));
    CHECK(back.physics->mode == PhysicsMode::server);
    CHECK(back.physics->friction == 0.3);

    j["physics"] = {{"mode", "server"}, {"restitution", 1.5}};
    CHECK(code_of([&] { entity_from_json(j); }) == "bad_message");
    j["physics"] = "server";
    j["solid"].erase("mass_kg");                         // the server cannot move a body without a mass
    CHECK(code_of([&] { entity_from_json(j); }) == "bad_message");
    j.erase("solid");
    CHECK(code_of([&] { entity_from_json(j); }) == "bad_message");
    j["physics"] = "static";                            // standing needs no shape
    CHECK(entity_from_json(j).physics->mode == PhysicsMode::static_);
    j["physics"] = 3;
    CHECK(code_of([&] { entity_from_json(j); }) == "bad_message");
}

TEST_CASE("world protocol v2: interest, chunk index and want", "[world][proto]") {
    const Interest in = interest_from_json(to_json(Interest{{100.0, -50.0, -120.0}, 3000.0, 9000.0}));
    CHECK(in.pos[2] == -120.0);
    CHECK(in.far_radius == 9000.0);
    CHECK(code_of([] { interest_from_json(json{{"pos", {0, 0, 0}}, {"radius", -1}}); }) == "bad_message");
    CHECK(code_of([] { interest_from_json(json{{"radius", 100}}); }) == "bad_message");

    ChunkHash h{};
    for (std::size_t i = 0; i < h.size(); ++i) h[i] = static_cast<std::uint8_t>(i * 17);
    CHECK(hash_hex(h) == "00112233445566778899aabbccddeeff");
    CHECK(hash_from_hex("00112233445566778899AABBCCDDEEFF") == h);
    CHECK(code_of([] { hash_from_hex("0011"); }) == "bad_message");
    CHECK(code_of([] { hash_from_hex("zz112233445566778899aabbccddeeff"); }) == "bad_message");

    ChunkIndex idx;
    idx.chunks = {{{0, -3, 7}, h, 81234}, {{1, 0, -1}, h, 900}};
    const json ji = to_json(idx);
    CHECK(ji["type"] == "chunks");
    CHECK(ji["chunks"][0]["key"] == json::array({0, -3, 7}));
    const ChunkIndex ib = chunk_index_from_json(ji);
    REQUIRE(ib.chunks.size() == 2);
    CHECK(ib.chunks[0].key == ChunkKey{0, -3, 7});
    CHECK(ib.chunks[1].bytes == 900u);
    json bad = ji;
    bad["chunks"][0]["key"] = json::array({2, 0, 0});    // there is no level 2
    CHECK(code_of([&] { chunk_index_from_json(bad); }) == "bad_message");
    bad["chunks"][0]["key"] = json::array({0, 0.5, 0});
    CHECK(code_of([&] { chunk_index_from_json(bad); }) == "bad_message");

    Want w;
    w.hashes = {h, h};
    CHECK(want_from_json(to_json(w)).hashes.size() == 2);
    w.hashes.assign(kMaxWant + 1, h);
    CHECK(code_of([&] { want_from_json(to_json(w)); }) == "limit");
}

TEST_CASE("world protocol v2: chunk frame bytes are frozen and round-trip", "[world][proto]") {
    Chunk c;
    c.key = {0, -2, 5};
    c.world_seed = 7;
    for (std::size_t i = 0; i < c.hash.size(); ++i) c.hash[i] = static_cast<std::uint8_t>(0xA0 + i);
    c.sections = {{fourcc("HGT "), 0, 1, std::string("\x01\x02\x03", 3)}, {fourcc("CLS "), 1, 2, std::string()}};
    const std::string bytes = encode_chunk(c);
    CHECK(bytes.size() == kChunkHeaderBytes + (12 + 3) + 12);
    // Header: 'RTWC', version 1, level 0, 2 sections, i = −2, j = 5, seed 7, hash.
    CHECK(bytes.substr(0, 24) == std::string("RTWC\x01\x00\x00\x02\xFE\xFF\xFF\xFF\x05\x00\x00\x00"
                                             "\x07\x00\x00\x00\x00\x00\x00\x00", 24));
    CHECK(static_cast<unsigned char>(bytes[24]) == 0xA0);
    // Section: tag 'HGT ', flags 0, format 1, length 3, bytes.
    CHECK(bytes.substr(40, 15) == std::string("HGT \x00\x00\x01\x00\x03\x00\x00\x00\x01\x02\x03", 15));

    const Chunk back = decode_chunk(bytes);
    CHECK(back.key == c.key);
    CHECK(back.hash == c.hash);
    CHECK(back.world_seed == 7u);
    REQUIRE(back.find(fourcc("CLS ")));
    CHECK(back.find(fourcc("CLS "))->flags == 1);
    CHECK(back.find(fourcc("CLS "))->format == 2);
    CHECK(back.find(fourcc("HGT "))->bytes == std::string("\x01\x02\x03", 3));
    CHECK_FALSE(back.find(fourcc("BLDG")));
    CHECK(encode_chunk(back) == bytes);

    CHECK(code_of([&] { decode_chunk(bytes.substr(0, bytes.size() - 1)); }) == "bad_message");   // cut short
    CHECK(code_of([&] { decode_chunk(bytes + "x"); }) == "bad_message");                           // extra bytes
    std::string wrong = bytes;
    wrong[0] = 'X';
    CHECK(code_of([&] { decode_chunk(wrong); }) == "bad_message");
    wrong = bytes;
    wrong[4] = 2;
    CHECK(code_of([&] { decode_chunk(wrong); }) == "unsupported_version");
    wrong = bytes;
    wrong[44] = 4;                                       // unknown section flag
    CHECK(code_of([&] { decode_chunk(wrong); }) == "bad_message");
    Chunk twice = c;
    twice.sections[1].tag = twice.sections[0].tag;
    CHECK(code_of([&] { decode_chunk(encode_chunk(twice)); }) == "bad_message");
    Limits small;
    small.max_message_bytes = 50;
    CHECK(code_of([&] { decode_chunk(bytes, small); }) == "limit");
}

TEST_CASE("world protocol v2: force, impulse, velocity and contact", "[world][proto]") {
    Force f;
    f.entity_id = 4;
    f.force = {0.0, 0.0, -200.0};
    f.at = Vec3d{1.0, 2.0, 3.0};
    const Force fb = force_from_json(to_json(f));
    CHECK(fb.force[2] == -200.0);
    REQUIRE(fb.at);
    CHECK((*fb.at)[1] == 2.0);
    CHECK(fb.hold_s == 0.1);
    CHECK(code_of([] { force_from_json(json{{"entity_id", 4}, {"hold_s", 0}}); }) == "bad_message");
    CHECK(code_of([] { force_from_json(json{{"entity_id", 0}}); }) == "bad_message");
    CHECK(code_of([] { force_from_json(json{{"entity_id", 4}, {"force", {1, 2}}}); }) == "bad_message");

    const Impulse ib = impulse_from_json(to_json(Impulse{4, {10.0, 0.0, 0.0}, std::nullopt}));
    CHECK(ib.impulse[0] == 10.0);
    CHECK_FALSE(ib.at);
    CHECK(code_of([] { impulse_from_json(json{{"entity_id", 4}}); }) == "bad_message");

    Velocity v;
    v.entity_id = 4;
    v.vel = Vec3d{0.0, 3.0, 0.0};
    const Velocity vb = velocity_from_json(to_json(v));
    CHECK((*vb.vel)[1] == 3.0);
    CHECK_FALSE(vb.rate);
    CHECK(code_of([] { velocity_from_json(json{{"entity_id", 4}}); }) == "bad_message");

    const Contact cb = contact_from_json(to_json(Contact{9, 0, "tree", {-30.0, 0.0, 0.0}, {5.0, 1.0, -2.0}, 12.5}));
    CHECK(cb.other == 0u);
    CHECK(cb.kind == "tree");
    CHECK(cb.impulse[0] == -30.0);
    CHECK(cb.time == 12.5);
}

TEST_CASE("canvas: the builders make the items of protocol section 5", "[canvas]") {
    namespace cv = fdm::world_proto::canvas;
    const auto t = cv::text(0.05, 0.08, "HOLD", 0.03, "#ffffff", "right", "mono-bold");
    CHECK(t["type"] == "text");
    CHECK(t["font"] == "mono-bold");
    CHECK(t["align"] == "right");
    CHECK_FALSE(cv::text(0, 0, "x").contains("font"));        // the default font is not written
    const auto p = cv::polygon({{0, 0}, {1, 0}, {0, 1}});
    CHECK(p["points"].size() == 6);
    const auto g = cv::group(0.5, 0.5, nlohmann::json::array({cv::line(-0.1, 0, 0.1, 0), cv::arc(0, 0, 0.1, -135, 135)}), -30.0);
    CHECK(g["rotate"] == -30.0);
    CHECK(g["items"].size() == 2);
    CHECK_FALSE(g.contains("scale"));
    const auto m = cv::overlay(7, "fpv", nlohmann::json::array({g}), 2.0);
    CHECK(m["type"] == "overlay");
    CHECK(m["kind"] == "canvas");
    CHECK(m["entity_id"] == 7);
    CHECK(m["data"]["ttl"] == 2.0);
    CHECK(m["data"]["items"][0]["type"] == "group");
    CHECK_FALSE(cv::overlay(7, "", nlohmann::json::array())["data"].contains("ttl"));
}
