#pragma once

#include <cstdint>
#include <string>
#include <utility>
#include <vector>

#include <nlohmann/json.hpp>

// The 2D canvas over the view (overlay kind "canvas", protocol section 5, docs/canvas.md): a participant's own
// drawing for whoever looks at its entity — an OSD, gauges, a cockpit. The world draws nothing of this kind itself.
//
// At the top level x and y are shares of the screen (0…1, x right, y down); sizes, widths and radii are shares of the
// screen HEIGHT. Inside a group everything is in shares of the screen height from the group's origin, so a drawing
// keeps its shape on any screen. Colours: "#rrggbb" or "#rrggbbaa". Items are drawn in their order.
//
//   using namespace fdm::world_proto::canvas;
//   json items = json::array({text(0.05, 0.08, "HOLD", 0.03, "#ffffff", "left", "mono-bold"),
//                             group(0.5, 0.5, {line(-0.1, 0, 0.1, 0)}, -roll_deg)});
//   send(overlay(entity_id, "fpv", items, 2.0).dump());        // ten times a second
namespace fdm::world_proto::canvas {

using json = nlohmann::json;

// Text; (x, y) is the start of its baseline; align: left, center, right. font: "sans", "mono", "mono-bold" (a mono
// character is 0.6 of `size` wide). outline: a dark edge around the letters.
inline json text(double x, double y, const std::string& s, double size = 0.03, const std::string& color = "#ffffff",
                 const std::string& align = "left", const std::string& font = "sans", bool outline = true) {
    json it{{"type", "text"}, {"x", x}, {"y", y}, {"text", s}, {"size", size}, {"color", color}, {"align", align}};
    if (font != "sans") it["font"] = font;
    if (!outline) it["outline"] = false;
    return it;
}
inline json line(double x, double y, double x2, double y2, const std::string& color = "#ffffff", double width = 0.002) {
    return {{"type", "line"}, {"x", x}, {"y", y}, {"x2", x2}, {"y2", y2}, {"color", color}, {"width", width}};
}
inline json points_of(const std::vector<std::pair<double, double>>& pts) {
    json flat = json::array();
    for (const auto& [x, y] : pts) flat.push_back(x), flat.push_back(y);
    return flat;
}
// A line through points (at most 512).
inline json polyline(const std::vector<std::pair<double, double>>& pts, const std::string& color = "#ffffff", double width = 0.002,
                     bool closed = false) {
    return {{"type", "polyline"}, {"points", points_of(pts)}, {"color", color}, {"width", width}, {"closed", closed}};
}
// A filled shape by its outline (not self-crossing).
inline json polygon(const std::vector<std::pair<double, double>>& pts, const std::string& color = "#ffffff") {
    return {{"type", "polygon"}, {"points", points_of(pts)}, {"color", color}};
}
inline json rect(double x, double y, double w, double h, const std::string& color = "#ffffff", bool fill = false, double width = 0.002) {
    return {{"type", "rect"}, {"x", x}, {"y", y}, {"w", w}, {"h", h}, {"color", color}, {"fill", fill}, {"width", width}};
}
inline json circle(double x, double y, double r, const std::string& color = "#ffffff", bool fill = false, double width = 0.002) {
    return {{"type", "circle"}, {"x", x}, {"y", y}, {"r", r}, {"color", color}, {"fill", fill}, {"width", width}};
}
// A part of a circle between two angles, degrees clockwise from "up".
inline json arc(double x, double y, double r, double from, double to, const std::string& color = "#ffffff", double width = 0.002) {
    return {{"type", "arc"}, {"x", x}, {"y", y}, {"r", r}, {"from", from}, {"to", to}, {"color", color}, {"width", width}};
}
// A frame filled from the left by value 0…1.
inline json bar(double x, double y, double w, double h, double value, const std::string& color = "#2ecc71") {
    return {{"type", "bar"}, {"x", x}, {"y", y}, {"w", w}, {"h", h}, {"value", value}, {"color", color}};
}
// A picture with its top-left corner at (x, y): src is a file path on the viewer's computer or
// "data:image/png;base64,…" (jpeg, webp; at most 4 MB). One of w, h may be 0: the picture keeps its proportions.
inline json image(double x, double y, const std::string& src, double w = 0.0, double h = 0.0) {
    return {{"type", "image"}, {"x", x}, {"y", y}, {"src", src}, {"w", w}, {"h", h}};
}
// Items in a frame of their own: origin at (x, y) of the parent, turned `rotate` degrees clockwise, scaled. Inside,
// positions and sizes are shares of the screen height.
inline json group(double x, double y, json items, double rotate = 0.0, double scale = 1.0) {
    json it{{"type", "group"}, {"x", x}, {"y", y}, {"items", std::move(items)}};
    if (rotate != 0.0) it["rotate"] = rotate;
    if (scale != 1.0) it["scale"] = scale;
    return it;
}
// The message that shows a drawing to whoever looks at the entity (camera "" = any camera and the third-person
// view). It replaces the previous drawing for that camera; ttl > 0: a viewer drops it that many seconds after the
// last one came.
inline json overlay(std::uint64_t entity_id, const std::string& camera, json items, double ttl = 0.0) {
    json data{{"items", std::move(items)}};
    if (ttl > 0.0) data["ttl"] = ttl;
    return {{"type", "overlay"}, {"entity_id", entity_id}, {"camera", camera}, {"kind", "canvas"}, {"data", std::move(data)}};
}

}  // namespace fdm::world_proto::canvas
