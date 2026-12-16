#include "fdm/world/proto/WorldProtocol.h"

#include <cmath>
#include <algorithm>
#include <bit>
#include <cstring>
#include <set>

namespace fdm::wp {

namespace {

[[noreturn]] void fail(const char* code, const std::string& what) { throw ProtocolError(code, what); }

const json& field(const json& j, const char* key) {
    static const json null;
    const auto it = j.find(key);
    return it == j.end() ? null : *it;
}

std::string str(const json& j, const char* key, bool required, const std::string& def = {}) {
    const json& v = field(j, key);
    if (v.is_null()) {
        if (required) fail("bad_message", std::string("missing ") + key);
        return def;
    }
    if (!v.is_string()) fail("bad_message", std::string(key) + " is not a string");
    return v.get<std::string>();
}

double num(const json& v, const std::string& what) {
    if (!v.is_number()) fail("bad_message", what + " is not a number");
    const double x = v.get<double>();
    if (!std::isfinite(x)) fail("bad_message", what + " is not finite");
    return x;
}

double num(const json& j, const char* key, double def) {
    const json& v = field(j, key);
    return v.is_null() ? def : num(v, key);
}

template <std::size_t N>
std::array<double, N> arr(const json& j, const char* key, std::array<double, N> def) {
    const json& v = field(j, key);
    if (v.is_null()) return def;
    if (!v.is_array() || v.size() != N) fail("bad_message", std::string(key) + " needs " + std::to_string(N) + " numbers");
    std::array<double, N> out{};
    for (std::size_t i = 0; i < N; ++i) out[i] = num(v[i], key);
    return out;
}

Quat unit_quat(const json& j, const char* key, const char* code = "bad_message") {
    const Quat q = arr<4>(j, key, Quat{1.0, 0.0, 0.0, 0.0});
    const double n = std::sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]);
    if (std::abs(n - 1.0) > 1e-3) fail(code, std::string(key) + " is not a unit quaternion");
    return q;
}

bool flag(const json& j, const char* key, bool def) {
    const json& v = field(j, key);
    if (v.is_null()) return def;
    if (!v.is_boolean()) fail("bad_message", std::string(key) + " is not true/false");
    return v.get<bool>();
}

std::uint64_t uint(const json& v, const std::string& what) {
    if (!v.is_number_unsigned() && !(v.is_number_integer() && v.get<std::int64_t>() >= 0))
        fail("bad_message", what + " is not an unsigned integer");
    return v.get<std::uint64_t>();
}

const json& list(const json& j, const char* key) {
    static const json empty = json::array();
    const json& v = field(j, key);
    if (v.is_null()) return empty;
    if (!v.is_array()) fail("bad_message", std::string(key) + " is not a list");
    return v;
}

constexpr const char* kJointNames[] = {"fixed", "hinge", "slider", "spin"};
constexpr const char* kStateNames[] = {"press", "release", "repeat"};
constexpr const char* kRoleNames[] = {"publisher", "viewer", "physics", "observer"};

constexpr const char* kPhysicsNames[] = {"static", "server", "owner"};

PhysicsMode physics_from_name(const std::string& name) {
    for (int i = 0; i < 3; ++i)
        if (name == kPhysicsNames[i]) return static_cast<PhysicsMode>(i);
    fail("bad_message", "physics is static, server or owner");
}

json credits_json(const std::vector<Credit>& list) {
    json a = json::array();
    for (const Credit& c : list) a.push_back({{"layer", c.layer}, {"text", c.text}, {"license", c.license}});
    return a;
}

json vec(const Vec3d& v) { return json::array({v[0], v[1], v[2]}); }
json quat(const Quat& q) { return json::array({q[0], q[1], q[2], q[3]}); }

}  // namespace

std::string_view role_name(Role r) { return kRoleNames[static_cast<int>(r)]; }
std::string_view physics_name(PhysicsMode m) { return kPhysicsNames[static_cast<int>(m)]; }

std::size_t EntitySpec::joint_count() const {
    std::size_t n = 0;
    for (const Node& node : nodes) n += node.joint.type != Joint::Type::fixed;
    return n;
}

// ---- envelope ----

Envelope parse_message(std::string_view text, const Limits& limits) {
    if (text.size() > limits.max_message_bytes)
        fail("limit", "message of " + std::to_string(text.size()) + " bytes, limit " +
                          std::to_string(limits.max_message_bytes));
    Envelope e;
    try {
        e.body = json::parse(text);
    } catch (const json::exception& ex) {
        fail("bad_message", std::string("not JSON: ") + ex.what());
    }
    if (!e.body.is_object()) fail("bad_message", "a message is a JSON object");
    e.type = str(e.body, "type", true);
    if (e.type.empty()) fail("bad_message", "empty type");
    if (const json& v = field(e.body, "id"); !v.is_null()) e.id = uint(v, "id");
    if (const json& v = field(e.body, "re"); !v.is_null()) e.re = uint(v, "re");
    return e;
}

json error_message(std::string_view code, std::string_view message, std::optional<std::uint64_t> re) {
    json j{{"type", "error"}, {"code", code}, {"message", message}};
    if (re) j["re"] = *re;
    return j;
}

json result_message(std::uint64_t re, json fields) {
    json j = fields.is_object() ? std::move(fields) : json::object();
    j["type"] = "result";
    j["re"] = re;
    return j;
}

// ---- session start ----

Hello hello_from_json(const json& j) {
    Hello h;
    if (str(j, "protocol", true) != kProtocol) fail("unsupported_version", "protocol is not rotonyx/world");
    h.version = static_cast<int>(uint(field(j, "version"), "version"));
    if (h.version < kMinVersion || h.version > kVersion)
        fail("unsupported_version", "version " + std::to_string(h.version) + ", this host speaks " +
                                        std::to_string(kMinVersion) + "…" + std::to_string(kVersion));
    if (j.contains("physics")) h.physics = physics_from_name(str(j, "physics", true));
    h.name = str(j, "name", false, "participant");
    for (const json& r : list(j, "roles")) {
        if (!r.is_string()) fail("bad_message", "role is not a string");
        bool known = false;
        for (int i = 0; i < 4; ++i)
            if (r == kRoleNames[i]) h.roles.push_back(static_cast<Role>(i)), known = true;
        if (!known) fail("bad_message", "unknown role " + r.get<std::string>());
    }
    return h;
}

json to_json(const Hello& h) {
    json roles = json::array();
    for (Role r : h.roles) roles.push_back(role_name(r));
    json j{{"type", "hello"}, {"protocol", kProtocol}, {"version", h.version}, {"name", h.name}, {"roles", roles}};
    if (h.physics != PhysicsMode::owner) j["physics"] = physics_name(h.physics);
    return j;
}

Welcome welcome_from_json(const json& j) {
    Welcome w;
    w.participant = uint(field(j, "participant"), "participant");
    const json& s = field(j, "session");
    if (!s.is_object()) fail("bad_message", "missing session");
    w.session.id = str(s, "id", true);
    const json& o = field(s, "origin");
    w.session.origin = {num(o, "lat", 0.0), num(o, "lon", 0.0), num(o, "alt", 0.0)};
    w.session.time = num(s, "time", 0.0);
    w.session.rate = num(s, "rate", 1.0);
    w.session.paused = s.contains("paused") && s["paused"].is_boolean() && s["paused"].get<bool>();
    w.session.world_seed = field(s, "world_seed").is_null() ? 0 : uint(field(s, "world_seed"), "world_seed");
    w.session.data_version = str(s, "data_version", false);
    const json& we = field(s, "weather");
    Weather& wt = w.session.weather;
    wt = {num(we, "qnh_hpa", wt.qnh_hpa), num(we, "temperature_c", wt.temperature_c), num(we, "wind_mps", 0.0),
          num(we, "wind_from_deg", 0.0), num(we, "turbulence", 0.0)};
    if (const json& sp = field(s, "spawn"); sp.is_object()) {
        Spawn& p = w.session.spawn;
        p = {num(sp, "n", 0.0), num(sp, "e", 0.0), num(sp, "agl_m", p.agl_m), num(sp, "yaw_deg", 0.0)};
    }
    if (const json& g = field(s, "chunks"); g.is_object()) {
        ChunkGrid& c = w.session.chunks;
        c = {num(g, "size_m", c.size_m), num(g, "far_size_m", c.far_size_m)};
        if (c.size_m <= 0.0 || c.far_size_m <= 0.0) fail("bad_message", "chunk sizes must be positive");
    }
    for (const json& c : list(s, "credits"))
        w.session.credits.push_back({str(c, "layer", false), str(c, "text", true), str(c, "license", false)});
    const json& l = field(j, "limits");
    Limits& lm = w.limits;
    if (l.is_object()) {
        lm.max_entities = static_cast<std::uint32_t>(num(l, "max_entities", lm.max_entities));
        lm.max_message_bytes = static_cast<std::uint32_t>(num(l, "max_message_bytes", lm.max_message_bytes));
        lm.max_joints = static_cast<std::uint32_t>(num(l, "max_joints", lm.max_joints));
        lm.max_cameras = static_cast<std::uint32_t>(num(l, "max_cameras", lm.max_cameras));
        lm.max_pose_rate_hz = num(l, "max_pose_rate_hz", lm.max_pose_rate_hz);
    }
    return w;
}

json to_json(const Welcome& w, std::optional<std::uint64_t> re) {
    const SessionInfo& s = w.session;
    const Weather& we = s.weather;
    json j{{"type", "welcome"},
           {"participant", w.participant},
           {"session",
            {{"id", s.id},
             {"origin", {{"lat", s.origin.lat}, {"lon", s.origin.lon}, {"alt", s.origin.alt}}},
             {"time", s.time},
             {"rate", s.rate},
             {"paused", s.paused},
             {"world_seed", s.world_seed},
             {"data_version", s.data_version},
             {"weather",
              {{"qnh_hpa", we.qnh_hpa}, {"temperature_c", we.temperature_c}, {"wind_mps", we.wind_mps},
               {"wind_from_deg", we.wind_from_deg}, {"turbulence", we.turbulence}}},
             {"spawn", {{"n", s.spawn.n}, {"e", s.spawn.e}, {"agl_m", s.spawn.agl_m}, {"yaw_deg", s.spawn.yaw_deg}}},
             {"chunks", {{"size_m", s.chunks.size_m}, {"far_size_m", s.chunks.far_size_m}}},
             {"credits", credits_json(s.credits)}}},
           {"limits",
            {{"max_entities", w.limits.max_entities}, {"max_message_bytes", w.limits.max_message_bytes},
             {"max_joints", w.limits.max_joints}, {"max_cameras", w.limits.max_cameras},
             {"max_pose_rate_hz", w.limits.max_pose_rate_hz}}}};
    if (re) j["re"] = *re;
    return j;
}

// ---- entities ----

Pose pose_from_json(const json& j) {
    if (!j.is_object()) fail("bad_message", "pose is an object {pos, quat}");
    return {arr<3>(j, "pos", Vec3d{}), unit_quat(j, "quat")};
}

json to_json(const Pose& p) { return {{"pos", vec(p.pos)}, {"quat", quat(p.quat)}}; }

// Model of an entity or of a node (a node may have its own: a car of primitives on wheel nodes).
Model model_from_json(const json& m, const std::string& where) {
    Model r;
    if (!m.is_object()) fail("bad_message", where + " is an object");
    const int kinds = m.contains("gltf") + m.contains("primitive") + m.contains("parts");
    if (kinds != 1) fail("bad_message", where + " needs exactly one of gltf, primitive, parts");
    if (m.contains("gltf")) {
        r.kind = Model::Kind::gltf;
        r.gltf = str(m, "gltf", true);
        if (r.gltf.empty()) fail("bad_message", where + ".gltf is empty");
    } else if (m.contains("primitive")) {
        const json& p = m["primitive"];
        r.kind = Model::Kind::primitive;
        r.shape = str(p, "shape", true);
        if (r.shape != "box" && r.shape != "sphere" && r.shape != "cylinder" && r.shape != "capsule")
            fail("bad_message", "primitive shape is box, sphere, cylinder or capsule");
        r.size = arr<3>(p, "size", r.size);
        for (double s : r.size)
            if (s <= 0.0) fail("bad_message", "primitive size must be positive");
        r.color = str(p, "color", false, r.color);
    } else {
        r.kind = Model::Kind::parts;
        r.parts = m["parts"];
        if (!r.parts.is_array()) fail("bad_message", where + ".parts is a list");
        if (m.contains("library")) {
            r.library = m["library"];
            if (!r.library.is_object()) fail("bad_message", where + ".library is {local_path, url}");
        }
    }
    return r;
}

json model_json(const Model& m) {
    switch (m.kind) {
        case Model::Kind::gltf: return {{"gltf", m.gltf}};
        case Model::Kind::primitive: return {{"primitive", {{"shape", m.shape}, {"size", vec(m.size)}, {"color", m.color}}}};
        case Model::Kind::parts: {
            json j{{"parts", m.parts}};
            if (!m.library.is_null()) j["library"] = m.library;
            return j;
        }
        case Model::Kind::none: break;
    }
    return nullptr;
}

EntitySpec entity_from_json(const json& j, const Limits& limits) {
    if (!j.is_object()) fail("bad_message", "an entity is a JSON object");
    EntitySpec e;
    e.name = str(j, "name", true);
    if (e.name.empty()) fail("bad_message", "entity name is empty");
    e.kind = str(j, "kind", false);
    if (j.contains("label")) e.label = str(j, "label", true);

    if (const json& m = field(j, "model"); !m.is_null()) e.model = model_from_json(m, "model");

    std::set<std::string> nodes;
    for (const json& n : list(j, "nodes")) {
        Node node;
        node.name = str(n, "name", true);
        if (node.name.empty() || !nodes.insert(node.name).second) fail("bad_message", "node names must be unique and not empty");
        node.parent = str(n, "parent", false);
        if (!node.parent.empty() && (node.parent == node.name || !nodes.contains(node.parent)))
            fail("bad_message", "node " + node.name + ": parent " + node.parent + " is not an earlier node");
        node.pos = arr<3>(n, "pos", node.pos);
        node.quat = unit_quat(n, "quat");
        if (const json& jt = field(n, "joint"); !jt.is_null()) {
            const std::string type = str(jt, "type", true);
            bool known = false;
            for (int i = 0; i < 4; ++i)
                if (type == kJointNames[i]) node.joint.type = static_cast<Joint::Type>(i), known = true;
            if (!known) fail("bad_message", "joint type is fixed, hinge, slider or spin");
            node.joint.axis = arr<3>(jt, "axis", node.joint.axis);
            const Vec3d& a = node.joint.axis;
            const double len = std::sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]);
            if (node.joint.type != Joint::Type::fixed && len < 1e-9) fail("bad_message", "joint axis is zero");
        }
        if (const json& nm = field(n, "model"); !nm.is_null()) node.model = model_from_json(nm, "node " + node.name + " model");
        e.nodes.push_back(std::move(node));
    }
    if (e.joint_count() > limits.max_joints)
        fail("limit", "entity has " + std::to_string(e.joint_count()) + " joints, limit " + std::to_string(limits.max_joints));

    std::set<std::string> cams;
    for (const json& c : list(j, "cameras")) {
        Camera cam;
        cam.name = str(c, "name", true);
        if (cam.name.empty() || !cams.insert(cam.name).second) fail("bad_message", "camera names must be unique and not empty");
        cam.node = str(c, "node", false);
        if (!cam.node.empty() && !nodes.contains(cam.node)) fail("bad_message", "camera " + cam.name + ": no node " + cam.node);
        cam.pos = arr<3>(c, "pos", cam.pos);
        cam.quat = unit_quat(c, "quat");
        cam.fov_deg = num(c, "fov_deg", cam.fov_deg);
        if (cam.fov_deg < 1.0 || cam.fov_deg > 179.0) fail("bad_message", "camera fov_deg is 1..179");
        cam.near = num(c, "near", cam.near);
        cam.far = num(c, "far", cam.far);
        if (cam.near <= 0.0 || (cam.far != 0.0 && cam.far <= cam.near)) fail("bad_message", "camera near > 0, far > near or 0");
        if (const json& cm = field(c, "capture_mouse"); !cm.is_null()) {
            if (!cm.is_boolean()) fail("bad_message", "camera capture_mouse is true or false");
            cam.capture_mouse = cm.get<bool>();
        }
        for (const json& fx : list(c, "effects")) {
            Effect eff;
            eff.type = str(fx, "type", true);
            eff.params = fx;
            eff.params.erase("type");
            if (eff.type == "interference") interference_from_json(eff.params);  // level 0…1, signal analog/digital
            cam.effects.push_back(std::move(eff));
        }
        e.cameras.push_back(std::move(cam));
    }
    if (e.cameras.size() > limits.max_cameras)
        fail("limit", "entity has " + std::to_string(e.cameras.size()) + " cameras, limit " + std::to_string(limits.max_cameras));

    std::set<std::string> actions;
    for (const json& in : list(j, "inputs")) {
        InputBinding b;
        b.action = str(in, "action", true);
        if (b.action.empty() || !actions.insert(b.action).second) fail("bad_message", "input actions must be unique and not empty");
        b.label = str(in, "label", false, b.action);
        b.key = str(in, "key", false);
        b.axis = str(in, "axis", false);
        if (b.key.empty() == b.axis.empty()) fail("bad_message", "input " + b.action + " needs exactly one of key, axis");
        e.inputs.push_back(std::move(b));
    }

    e.solid = field(j, "solid");
    if (!e.solid.is_null() && !e.solid.is_object()) fail("bad_message", "solid is an object");
    if (const json& p = field(j, "pose"); !p.is_null()) e.pose = pose_from_json(p);
    e.persist = flag(j, "persist", false);
    if (const json& ph = field(j, "physics"); !ph.is_null()) {
        Physics p;
        if (ph.is_string()) {
            p.mode = physics_from_name(ph.get<std::string>());
        } else if (ph.is_object()) {
            p.mode = physics_from_name(str(ph, "mode", true));
            p.friction = num(ph, "friction", p.friction);
            p.restitution = num(ph, "restitution", p.restitution);
            if (p.friction < 0.0 || p.friction > 2.0) fail("bad_message", "physics friction is 0…2");
            if (p.restitution < 0.0 || p.restitution > 1.0) fail("bad_message", "physics restitution is 0…1");
            if (const json& vj = field(ph, "vehicle"); !vj.is_null()) {
                if (!vj.is_object()) fail("bad_message", "physics vehicle is an object");
                Vehicle v;
                const json& ws = field(vj, "wheels");
                if (!ws.is_array() || ws.size() < 2 || ws.size() > 8) fail("bad_message", "a vehicle has 2 … 8 wheels");
                for (const json& wj : ws) {
                    if (!wj.is_object()) fail("bad_message", "a wheel is an object");
                    Wheel w;
                    if (!wj.contains("pos")) fail("bad_message", "a wheel needs pos");
                    w.pos = arr<3>(wj, "pos", Vec3d{});
                    w.radius = num(wj, "radius", w.radius), w.width = num(wj, "width", w.width);
                    w.steer = flag(wj, "steer", false), w.drive = flag(wj, "drive", true), w.handbrake = flag(wj, "handbrake", false);
                    for (const auto& [key, to] : {std::pair{"travel_joint", &w.travel_joint}, std::pair{"steer_joint", &w.steer_joint}, std::pair{"spin_joint", &w.spin_joint}})
                        if (const json& nj = field(wj, key); nj.is_string()) *to = nj.get<std::string>();
                        else if (!nj.is_null()) fail("bad_message", std::string("a wheel's ") + key + " is a node's name");
                    if (!(w.radius > 0.02 && w.radius < 3.0) || !(w.width > 0.01 && w.width < 2.0)) fail("bad_message", "wheel radius 0.02…3 m, width 0.01…2 m");
                    v.wheels.push_back(w);
                }
                v.travel_m = num(vj, "travel_m", v.travel_m), v.spring_hz = num(vj, "spring_hz", v.spring_hz), v.damping = num(vj, "damping", v.damping);
                v.engine_nm = num(vj, "engine_nm", v.engine_nm), v.rpm_max = num(vj, "rpm_max", v.rpm_max);
                v.brake_nm = num(vj, "brake_nm", v.brake_nm), v.handbrake_nm = num(vj, "handbrake_nm", v.handbrake_nm);
                v.steer_max_deg = num(vj, "steer_max_deg", v.steer_max_deg);
                if (!(v.travel_m > 0.0 && v.travel_m < 2.0) || !(v.spring_hz > 0.1 && v.spring_hz < 20.0) || v.damping < 0.0 || v.damping > 1.0 ||
                    !(v.engine_nm >= 0.0) || !(v.rpm_max > 100.0) || !(v.brake_nm >= 0.0) || !(v.handbrake_nm >= 0.0) ||
                    v.steer_max_deg < 0.0 || v.steer_max_deg > 80.0)
                    fail("bad_message", "vehicle numbers out of range");
                if (p.mode != PhysicsMode::server) fail("bad_message", "a vehicle is driven by the server: physics mode server");
                p.vehicle = std::move(v);
            }
        } else {
            fail("bad_message", "physics is a mode name or {mode, friction, restitution}");
        }
        if (p.mode == PhysicsMode::server) {   // the server must know what the body collides with and how heavy it is
            if (!e.solid.is_object() || !e.solid.contains("convexes") || !e.solid["convexes"].is_array() ||
                e.solid["convexes"].empty())
                fail("bad_message", "physics server needs a solid with convexes");
            if (!e.solid.contains("mass_kg") || !e.solid["mass_kg"].is_number() || !(e.solid["mass_kg"].get<double>() > 0.0))
                fail("bad_message", "physics server needs solid.mass_kg > 0");
        }
        e.physics = p;
    }
    return e;
}

json to_json(const EntitySpec& e) {
    json j{{"name", e.name}};
    if (!e.kind.empty()) j["kind"] = e.kind;
    if (e.label) j["label"] = *e.label;
    if (e.model.kind != Model::Kind::none) j["model"] = model_json(e.model);
    if (!e.nodes.empty()) {
        json nodes = json::array();
        for (const Node& n : e.nodes) {
            json jn{{"name", n.name}, {"pos", vec(n.pos)}, {"quat", quat(n.quat)}};
            if (!n.parent.empty()) jn["parent"] = n.parent;
            if (n.model.kind != Model::Kind::none) jn["model"] = model_json(n.model);
            if (n.joint.type != Joint::Type::fixed)
                jn["joint"] = {{"type", kJointNames[static_cast<int>(n.joint.type)]}, {"axis", vec(n.joint.axis)}};
            nodes.push_back(std::move(jn));
        }
        j["nodes"] = std::move(nodes);
    }
    if (!e.cameras.empty()) {
        json cams = json::array();
        for (const Camera& c : e.cameras) {
            json jc{{"name", c.name}, {"pos", vec(c.pos)}, {"quat", quat(c.quat)}, {"fov_deg", c.fov_deg}, {"near", c.near},
                    {"far", c.far}};
            if (!c.node.empty()) jc["node"] = c.node;
            if (c.capture_mouse) jc["capture_mouse"] = true;
            if (!c.effects.empty()) {
                json fx = json::array();
                for (const Effect& eff : c.effects) {
                    json je = eff.params;
                    je["type"] = eff.type;
                    fx.push_back(std::move(je));
                }
                jc["effects"] = std::move(fx);
            }
            cams.push_back(std::move(jc));
        }
        j["cameras"] = std::move(cams);
    }
    if (!e.inputs.empty()) {
        json ins = json::array();
        for (const InputBinding& b : e.inputs) {
            json jb{{"action", b.action}, {"label", b.label}};
            if (!b.key.empty()) jb["key"] = b.key;
            if (!b.axis.empty()) jb["axis"] = b.axis;
            ins.push_back(std::move(jb));
        }
        j["inputs"] = std::move(ins);
    }
    if (!e.solid.is_null()) j["solid"] = e.solid;
    if (e.pose) j["pose"] = to_json(*e.pose);
    if (e.persist) j["persist"] = true;
    if (e.physics) {
        j["physics"] = {{"mode", physics_name(e.physics->mode)}, {"friction", e.physics->friction},
                        {"restitution", e.physics->restitution}};
        if (const auto& v = e.physics->vehicle) {
            json ws = json::array();
            for (const Wheel& w : v->wheels) {
                ws.push_back({{"pos", vec(w.pos)}, {"radius", w.radius}, {"width", w.width}, {"steer", w.steer}, {"drive", w.drive},
                              {"handbrake", w.handbrake}});
                if (!w.travel_joint.empty()) ws.back()["travel_joint"] = w.travel_joint;
                if (!w.steer_joint.empty()) ws.back()["steer_joint"] = w.steer_joint;
                if (!w.spin_joint.empty()) ws.back()["spin_joint"] = w.spin_joint;
            }
            j["physics"]["vehicle"] = {{"wheels", ws}, {"travel_m", v->travel_m}, {"spring_hz", v->spring_hz}, {"damping", v->damping},
                                       {"engine_nm", v->engine_nm}, {"rpm_max", v->rpm_max}, {"brake_nm", v->brake_nm},
                                       {"handbrake_nm", v->handbrake_nm}, {"steer_max_deg", v->steer_max_deg}};
        }
    }
    return j;
}

SpawnItem spawn_item_from_json(const json& j, const Limits& limits) {
    if (!j.is_object()) fail("bad_message", "a spawn item is an object");
    SpawnItem item;
    if (j.contains("template")) {
        item.template_name = str(j, "template", true);
        item.name = str(j, "name", true);
        if (item.template_name.empty() || item.name.empty()) fail("bad_message", "template copy needs template and name");
        if (const json& p = field(j, "pose"); !p.is_null()) item.pose = pose_from_json(p);
    } else {
        item.spec = entity_from_json(j, limits);
    }
    return item;
}

// ---- input ----

InputEvent input_from_json(const json& j) {
    InputEvent e;
    e.entity_id = static_cast<EntityId>(uint(field(j, "entity_id"), "entity_id"));
    e.viewer = field(j, "viewer").is_null() ? 0 : uint(field(j, "viewer"), "viewer");
    e.action = str(j, "action", false);
    e.key = str(j, "key", false);
    e.axis = str(j, "axis", false);
    if (!e.action.empty() + !e.key.empty() + !e.axis.empty() != 1) fail("bad_message", "input needs exactly one of action, key, axis");
    const std::string state = str(j, "state", false, "press");
    bool known = false;
    for (int i = 0; i < 3; ++i)
        if (state == kStateNames[i]) e.state = static_cast<InputEvent::State>(i), known = true;
    if (!known) fail("bad_message", "input state is press, release or repeat");
    e.value = num(j, "value", 0.0);
    return e;
}

json to_json(const InputEvent& e) {
    json j{{"type", "input"}, {"entity_id", e.entity_id}, {"state", kStateNames[static_cast<int>(e.state)]}, {"value", e.value}};
    if (e.viewer) j["viewer"] = e.viewer;
    if (!e.action.empty()) j["action"] = e.action;
    if (!e.key.empty()) j["key"] = e.key;
    if (!e.axis.empty()) j["axis"] = e.axis;
    return j;
}

// ---- pose frame ----
// Numbers are written byte by byte in little-endian: the format does not depend on the machine or compiler (no
// memcpy of structs — alignment and byte order differ between platforms).

namespace {

template <typename T>
void put(std::string& out, T v) {
    unsigned char b[sizeof(T)];
    std::memcpy(b, &v, sizeof(T));
    if constexpr (std::endian::native == std::endian::big) std::reverse(b, b + sizeof(T));
    out.append(reinterpret_cast<const char*>(b), sizeof(T));
}

struct Reader {
    std::string_view s;
    std::size_t at = 0;
    const char* what = "pose frame";
    template <typename T>
    T get() {
        if (at + sizeof(T) > s.size()) fail("bad_message", std::string(what) + " is cut short");
        unsigned char b[sizeof(T)];
        std::memcpy(b, s.data() + at, sizeof(T));
        if constexpr (std::endian::native == std::endian::big) std::reverse(b, b + sizeof(T));
        at += sizeof(T);
        T v;
        std::memcpy(&v, b, sizeof(T));
        return v;
    }
};

}  // namespace

std::string encode_pose_frame(const PoseFrame& f) {
    if (f.entries.size() > 0xFFFF) fail("limit", "more than 65535 entities in one pose frame");
    std::string out;
    out.reserve(kPoseHeaderBytes + f.entries.size() * 48);
    put<std::uint32_t>(out, kPoseMagic);
    put<std::uint16_t>(out, kPoseVersion);
    put<std::uint16_t>(out, static_cast<std::uint16_t>(f.entries.size()));
    put<double>(out, f.time);
    for (const PoseEntry& e : f.entries) {
        if (e.joints.size() > 0xFFFF) fail("limit", "too many joint values");
        put<std::uint32_t>(out, e.entity_id);
        put<std::uint16_t>(out, static_cast<std::uint16_t>((e.vel ? 1 : 0) | (e.rate ? 2 : 0)));
        put<std::uint16_t>(out, static_cast<std::uint16_t>(e.joints.size()));
        for (double x : e.pose.pos) put<double>(out, x);
        for (double q : e.pose.quat) put<float>(out, static_cast<float>(q));
        if (e.vel) for (float v : *e.vel) put<float>(out, v);
        if (e.rate) for (float v : *e.rate) put<float>(out, v);
        for (float v : e.joints) put<float>(out, v);
    }
    return out;
}

PoseFrame decode_pose_frame(std::string_view bytes, const Limits& limits) {
    Reader r{bytes};
    if (r.get<std::uint32_t>() != kPoseMagic) fail("bad_message", "not a pose frame (magic)");
    if (const auto v = r.get<std::uint16_t>(); v != kPoseVersion) fail("unsupported_version", "pose frame version " + std::to_string(v));
    const std::uint16_t count = r.get<std::uint16_t>();
    PoseFrame f;
    f.time = r.get<double>();
    if (!std::isfinite(f.time)) fail("bad_pose", "frame time is not finite");
    f.entries.reserve(count);
    const auto finite = [](float x) { return std::isfinite(x); };
    for (std::uint16_t i = 0; i < count; ++i) {
        PoseEntry e;
        e.entity_id = r.get<std::uint32_t>();
        const std::uint16_t flags = r.get<std::uint16_t>();
        const std::uint16_t joints = r.get<std::uint16_t>();
        if (flags & ~3u) fail("bad_message", "unknown pose flags");
        if (joints > limits.max_joints) fail("limit", "pose with " + std::to_string(joints) + " joint values");
        for (double& x : e.pose.pos) {
            x = r.get<double>();
            if (!std::isfinite(x)) fail("bad_pose", "position is not finite");
        }
        double n2 = 0.0;
        for (double& q : e.pose.quat) {
            const float v = r.get<float>();
            if (!finite(v)) fail("bad_pose", "quaternion is not finite");
            q = v;
            n2 += q * q;
        }
        if (std::abs(std::sqrt(n2) - 1.0) > 1e-3) fail("bad_pose", "quaternion is not unit length");
        const auto vec3 = [&]() {
            std::array<float, 3> a{};
            for (float& v : a) {
                v = r.get<float>();
                if (!finite(v)) fail("bad_pose", "velocity or rate is not finite");
            }
            return a;
        };
        if (flags & 1) e.vel = vec3();
        if (flags & 2) e.rate = vec3();
        e.joints.resize(joints);
        for (float& v : e.joints) {
            v = r.get<float>();
            if (!finite(v)) fail("bad_pose", "joint value is not finite");
        }
        f.entries.push_back(std::move(e));
    }
    if (r.at != bytes.size()) fail("bad_message", "extra bytes after the pose frame");
    return f;
}

// --- Camera interference ---

Interference interference_from_json(const json& params, const Interference& base) {
    if (!params.is_object()) fail("bad_message", "interference parameters are an object {level, signal}");
    Interference v = base;
    if (params.contains("level")) {
        v.level = num(params["level"], "level");
        if (v.level < 0.0 || v.level > 1.0) fail("bad_message", "interference level is 0…1");
    }
    if (params.contains("signal")) {
        const std::string sig = str(params, "signal", true);
        if (sig == "digital") v.signal = Interference::Signal::digital;
        else if (sig == "analog") v.signal = Interference::Signal::analog;
        else fail("bad_message", "interference signal is analog or digital");
    }
    return v;
}

json to_json(const Interference& v) {
    return {{"level", v.level}, {"signal", v.signal == Interference::Signal::digital ? "digital" : "analog"}};
}

// ---- v2: the world in chunks ----

namespace {

Vec3d vec3(const json& j, const char* key) {
    if (!j.contains(key)) fail("bad_message", std::string("missing ") + key);
    return arr<3>(j, key, Vec3d{});
}

std::optional<Vec3d> opt_vec3(const json& j, const char* key) {
    if (field(j, key).is_null()) return std::nullopt;
    return arr<3>(j, key, Vec3d{});
}

EntityId entity_of(const json& j) {
    const std::uint64_t id = uint(field(j, "entity_id"), "entity_id");
    if (id == 0 || id > 0xFFFFFFFFull) fail("bad_message", "entity_id is 1…4294967295");
    return static_cast<EntityId>(id);
}

ChunkKey key_from_json(const json& j) {
    if (!j.is_array() || j.size() != 3) fail("bad_message", "chunk key is [level, i, j]");
    for (const json& v : j)
        if (!v.is_number_integer()) fail("bad_message", "chunk key holds integers");
    const auto level = j[0].get<std::int64_t>(), i = j[1].get<std::int64_t>(), jj = j[2].get<std::int64_t>();
    if (level < 0 || level > 1) fail("bad_message", "chunk level is 0 or 1");
    constexpr std::int64_t kMax = 1 << 20;   // ±1 million km with margin; beyond is an error, not an overflow
    if (i < -kMax || i > kMax || jj < -kMax || jj > kMax) fail("bad_message", "chunk index out of range");
    return {static_cast<std::uint8_t>(level), static_cast<std::int32_t>(i), static_cast<std::int32_t>(jj)};
}

json key_json(const ChunkKey& k) { return json::array({k.level, k.i, k.j}); }

}  // namespace

Interest interest_from_json(const json& j) {
    Interest v;
    v.pos = vec3(j, "pos");
    v.radius = num(j, "radius", v.radius);
    v.far_radius = num(j, "far_radius", 0.0);
    if (v.radius <= 0.0 || v.radius > 20000.0) fail("bad_message", "interest radius is 0…20000 m");
    if (v.far_radius < 0.0 || v.far_radius > 50000.0) fail("bad_message", "interest far_radius is 0…50000 m");
    return v;
}

json to_json(const Interest& v) {
    return {{"type", "interest"}, {"pos", vec(v.pos)}, {"radius", v.radius}, {"far_radius", v.far_radius}};
}

std::string hash_hex(const ChunkHash& h) {
    static constexpr char kHex[] = "0123456789abcdef";
    std::string s;
    s.reserve(32);
    for (std::uint8_t b : h) s += kHex[b >> 4], s += kHex[b & 15];
    return s;
}

ChunkHash hash_from_hex(std::string_view hex) {
    if (hex.size() != 32) fail("bad_message", "chunk hash is 32 hex digits");
    const auto digit = [](char c) -> int {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'a' && c <= 'f') return c - 'a' + 10;
        if (c >= 'A' && c <= 'F') return c - 'A' + 10;
        fail("bad_message", "chunk hash is 32 hex digits");
    };
    ChunkHash h{};
    for (std::size_t i = 0; i < 16; ++i) h[i] = static_cast<std::uint8_t>(digit(hex[2 * i]) << 4 | digit(hex[2 * i + 1]));
    return h;
}

ChunkIndex chunk_index_from_json(const json& j) {
    ChunkIndex v;
    for (const json& c : list(j, "chunks")) {
        if (!c.is_object()) fail("bad_message", "chunk index item is {key, hash, bytes}");
        ChunkIndex::Item it;
        it.key = key_from_json(field(c, "key"));
        it.hash = hash_from_hex(str(c, "hash", true));
        it.bytes = static_cast<std::uint32_t>(field(c, "bytes").is_null() ? 0 : uint(field(c, "bytes"), "bytes"));
        v.chunks.push_back(it);
    }
    return v;
}

json to_json(const ChunkIndex& v) {
    json a = json::array();
    for (const auto& it : v.chunks) a.push_back({{"key", key_json(it.key)}, {"hash", hash_hex(it.hash)}, {"bytes", it.bytes}});
    return {{"type", "chunks"}, {"chunks", std::move(a)}};
}

Want want_from_json(const json& j) {
    Want v;
    const json& hs = list(j, "hashes");
    if (hs.size() > kMaxWant) fail("limit", "want asks for " + std::to_string(hs.size()) + " chunks, limit 256");
    for (const json& h : hs) {
        if (!h.is_string()) fail("bad_message", "want hashes are strings");
        v.hashes.push_back(hash_from_hex(h.get<std::string>()));
    }
    return v;
}

json to_json(const Want& v) {
    json a = json::array();
    for (const ChunkHash& h : v.hashes) a.push_back(hash_hex(h));
    return {{"type", "want"}, {"hashes", std::move(a)}};
}

const ChunkSection* Chunk::find(std::uint32_t tag) const {
    for (const ChunkSection& s : sections)
        if (s.tag == tag) return &s;
    return nullptr;
}

std::string encode_chunk(const Chunk& c) {
    if (c.sections.size() > 255) fail("limit", "more than 255 sections in a chunk");
    std::size_t total = kChunkHeaderBytes;
    for (const ChunkSection& s : c.sections) total += 12 + s.bytes.size();
    std::string out;
    out.reserve(total);
    put<std::uint32_t>(out, kChunkMagic);
    put<std::uint16_t>(out, kChunkVersion);
    put<std::uint8_t>(out, c.key.level);
    put<std::uint8_t>(out, static_cast<std::uint8_t>(c.sections.size()));
    put<std::int32_t>(out, c.key.i);
    put<std::int32_t>(out, c.key.j);
    put<std::uint64_t>(out, c.world_seed);
    out.append(reinterpret_cast<const char*>(c.hash.data()), c.hash.size());
    for (const ChunkSection& s : c.sections) {
        if (s.bytes.size() > 0xFFFFFFFFull) fail("limit", "chunk section over 4 GB");
        put<std::uint32_t>(out, s.tag);
        put<std::uint16_t>(out, s.flags);
        put<std::uint16_t>(out, s.format);
        put<std::uint32_t>(out, static_cast<std::uint32_t>(s.bytes.size()));
        out += s.bytes;
    }
    return out;
}

Chunk decode_chunk(std::string_view bytes, const Limits& limits) {
    if (bytes.size() > limits.max_message_bytes) fail("limit", "chunk of " + std::to_string(bytes.size()) + " bytes");
    Reader r{bytes, 0, "chunk"};
    if (r.get<std::uint32_t>() != kChunkMagic) fail("bad_message", "not a chunk (magic)");
    if (const auto v = r.get<std::uint16_t>(); v != kChunkVersion) fail("unsupported_version", "chunk version " + std::to_string(v));
    Chunk c;
    c.key.level = r.get<std::uint8_t>();
    if (c.key.level > 1) fail("bad_message", "chunk level is 0 or 1");
    const std::uint8_t count = r.get<std::uint8_t>();
    c.key.i = r.get<std::int32_t>();
    c.key.j = r.get<std::int32_t>();
    c.world_seed = r.get<std::uint64_t>();
    for (std::uint8_t& b : c.hash) b = r.get<std::uint8_t>();
    std::set<std::uint32_t> tags;
    for (std::uint8_t k = 0; k < count; ++k) {
        ChunkSection s;
        s.tag = r.get<std::uint32_t>();
        s.flags = r.get<std::uint16_t>();
        s.format = r.get<std::uint16_t>();
        const std::uint32_t n = r.get<std::uint32_t>();
        if (s.flags & ~1u) fail("bad_message", "unknown chunk section flags");
        if (!tags.insert(s.tag).second) fail("bad_message", "a chunk section appears twice");
        if (n > bytes.size() - r.at) fail("bad_message", "chunk is cut short");
        s.bytes.assign(bytes.substr(r.at, n));
        r.at += n;
        c.sections.push_back(std::move(s));
    }
    if (r.at != bytes.size()) fail("bad_message", "extra bytes after the chunk");
    return c;
}

// ---- v2: bodies the server moves ----

Force force_from_json(const json& j) {
    Force v;
    v.entity_id = entity_of(j);
    v.force = arr<3>(j, "force", Vec3d{});
    v.torque = arr<3>(j, "torque", Vec3d{});
    v.at = opt_vec3(j, "at");
    v.hold_s = num(j, "hold_s", v.hold_s);
    if (!(v.hold_s > 0.0 && v.hold_s <= 5.0)) fail("bad_message", "force hold_s is 0…5 s");
    return v;
}

json to_json(const Force& v) {
    json j{{"type", "force"}, {"entity_id", v.entity_id}, {"force", vec(v.force)}, {"torque", vec(v.torque)}, {"hold_s", v.hold_s}};
    if (v.at) j["at"] = vec(*v.at);
    return j;
}

Impulse impulse_from_json(const json& j) {
    Impulse v;
    v.entity_id = entity_of(j);
    v.impulse = vec3(j, "impulse");
    v.at = opt_vec3(j, "at");
    return v;
}

json to_json(const Impulse& v) {
    json j{{"type", "impulse"}, {"entity_id", v.entity_id}, {"impulse", vec(v.impulse)}};
    if (v.at) j["at"] = vec(*v.at);
    return j;
}

Velocity velocity_from_json(const json& j) {
    Velocity v;
    v.entity_id = entity_of(j);
    v.vel = opt_vec3(j, "vel");
    v.rate = opt_vec3(j, "rate");
    if (!v.vel && !v.rate) fail("bad_message", "velocity needs vel or rate");
    return v;
}

json to_json(const Velocity& v) {
    json j{{"type", "velocity"}, {"entity_id", v.entity_id}};
    if (v.vel) j["vel"] = vec(*v.vel);
    if (v.rate) j["rate"] = vec(*v.rate);
    return j;
}

Contact contact_from_json(const json& j) {
    Contact v;
    v.entity_id = entity_of(j);
    v.other = static_cast<EntityId>(field(j, "other").is_null() ? 0 : uint(field(j, "other"), "other"));
    v.kind = str(j, "kind", true);
    v.impulse = vec3(j, "impulse");
    v.at = vec3(j, "at");
    v.time = num(j, "time", 0.0);
    return v;
}

json to_json(const Contact& v) {
    return {{"type", "contact"}, {"entity_id", v.entity_id}, {"other", v.other}, {"kind", v.kind},
            {"impulse", vec(v.impulse)}, {"at", vec(v.at)}, {"time", v.time}};
}

Drive drive_from_json(const json& j) {
    Drive d;
    d.entity_id = entity_of(j);
    d.throttle = num(j, "throttle", 0.0), d.steer = num(j, "steer", 0.0), d.brake = num(j, "brake", 0.0), d.handbrake = num(j, "handbrake", 0.0);
    if (d.throttle < -1.0 || d.throttle > 1.0 || d.steer < -1.0 || d.steer > 1.0 || d.brake < 0.0 || d.brake > 1.0 || d.handbrake < 0.0 ||
        d.handbrake > 1.0)
        fail("bad_message", "drive: throttle and steer −1…1, brake and handbrake 0…1");
    return d;
}

json to_json(const Drive& d) {
    return {{"type", "drive"}, {"entity_id", d.entity_id}, {"throttle", d.throttle}, {"steer", d.steer}, {"brake", d.brake},
            {"handbrake", d.handbrake}};
}

}  // namespace fdm::wp
