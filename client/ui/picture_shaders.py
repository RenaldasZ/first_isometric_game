"""What is done with the finished picture of the world: soft shadows in corners and a glow around fire.

Everything here works on whole pictures and knows nothing about people or trees, so it helps every place in the same way.
"""
from panda3d.core import Shader

_VERTEX = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix;
in vec4 p3d_Vertex;
out vec2 at;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    at = gl_Position.xy * 0.5 + 0.5;
}
"""

# Corners and places under things get less light from the sky. For every point we look how much stands above it nearby.
_CORNERS = """#version 150
uniform sampler2D depth;
uniform vec4 view;  // how wide and high the picture is in tiles, and the nearest and the farthest distance
in vec2 at;
out vec4 fragment_color;

const int CHECKS = 14;
const float REACH = 0.75;  // tiles

vec3 place(vec2 p) {
    return vec3((p - 0.5) * view.xy, -mix(view.z, view.w, texture(depth, p).r));
}

// The side on which the depth changes less belongs to the same surface.
vec3 slope(vec3 here, vec2 step) {
    vec3 after = place(at + step) - here, before = here - place(at - step);
    return abs(after.z) < abs(before.z) ? after : before;
}

void main() {
    vec2 pixel = 1.0 / vec2(textureSize(depth, 0));
    vec3 here = place(at);
    vec3 normal = normalize(cross(slope(here, vec2(pixel.x, 0.0)), slope(here, vec2(0.0, pixel.y))));
    float turn = 6.283 * fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
    float hidden = 0.0, seen = 0.001;
    for (int i = 0; i < CHECKS; i++) {
        float far = (float(i) + 0.5) / float(CHECKS), angle = turn + float(i) * 2.4;
        vec2 aside = vec2(cos(angle), sin(angle)) * REACH * far;
        vec2 there = at + aside / view.xy;
        if (there != clamp(there, 0.0, 1.0)) continue;  // nobody knows what is outside the picture
        seen += 1.0;
        vec3 way = place(there) - here;
        float away = dot(way, way);
        hidden += max(dot(way, normal) - 0.035, 0.0) / (away + 0.02) * max(1.0 - away / (REACH * REACH), 0.0);
    }
    fragment_color = vec4(exp(-2.6 * hidden / seen) * 0.62 + 0.38);  // some light comes even between leaves
}
"""

# Only what is brighter than a sunlit wall glows: fire, embers, sparks on the water.
_BRIGHT = """#version 150
uniform sampler2D world;
in vec2 at;
out vec4 fragment_color;
void main() {
    vec2 pixel = 1.0 / vec2(textureSize(world, 0));
    vec3 color = vec3(0.0);
    for (int x = 0; x < 2; x++) for (int y = 0; y < 2; y++) {
        vec3 c = texture(world, at + (vec2(x, y) * 2.0 - 1.0) * pixel).rgb;
        float fiery = smoothstep(0.62, 0.90, c.r - c.b) * smoothstep(0.90, 1.0, c.r);
        float dazzling = smoothstep(0.965, 1.0, min(c.r, min(c.g, c.b)));
        color += c * c * vec3(1.0, 0.78, 0.7) * max(fiery, 0.6 * dazzling);
    }
    fragment_color = vec4(min(color * 0.7, 1.0), 1.0);
}
"""

_BLUR = """#version 150
uniform sampler2D image;
uniform vec2 way;
in vec2 at;
out vec4 fragment_color;
void main() {
    vec2 step = 1.0 * way / vec2(textureSize(image, 0));
    vec3 color = vec3(0.0);
    float all = 0.0;
    for (int i = -7; i <= 7; i++) {
        float weight = exp(-float(i * i) / 18.0);
        color += texture(image, at + step * float(i)).rgb * weight;
        all += weight;
    }
    fragment_color = vec4(color / all, 1.0);
}
"""

_FINISH = """#version 150
uniform sampler2D world;
uniform sampler2D depth;
uniform sampler2D corners;
uniform sampler2D glow;
uniform vec4 view;
uniform vec2 strength;  // of the shadows in corners, and of the glow
in vec2 at;
out vec4 fragment_color;

float distance_at(vec2 p) { return mix(view.z, view.w, texture(depth, p).r); }

void main() {
    vec3 color = texture(world, at).rgb;
    // The shadows are a little grainy, so mix 16 neighbours, but only those that lie on the same surface.
    vec2 pixel = 1.0 / vec2(textureSize(corners, 0));
    float here = distance_at(at), light = 0.0, all = 0.0;
    for (int x = 0; x < 4; x++) for (int y = 0; y < 4; y++) {
        vec2 p = at + (vec2(x, y) - 1.5) * pixel;
        float weight = 1.0 / (0.02 + abs(distance_at(p) - here));
        light += texture(corners, p).r * weight;
        all += weight;
    }
    light = mix(1.0, light / all, strength.x);
    // Shadows between things are warm, not grey; and fire itself has none.
    float shines = smoothstep(0.75, 1.0, max(color.r, max(color.g, color.b)));
    color *= mix(pow(vec3(light), vec3(0.88, 1.0, 1.06)), vec3(1.0), 0.6 * shines);
    vec3 halo = texture(glow, at).rgb * strength.y;
    color += halo * (1.0 - color);
    // As a photographer would finish it: more color, deeper contrast, cool shadows and warm light, darker corners.
    float bright = dot(color, vec3(0.30, 0.59, 0.11));
    color = max(mix(vec3(bright), color, 1.10), 0.0);
    color = mix(color, color * color * (3.0 - 2.0 * color), 0.10 * smoothstep(0.05, 0.40, bright));
    color *= mix(vec3(0.97, 1.00, 1.06), vec3(1.035, 1.005, 0.95), smoothstep(0.10, 0.75, bright));
    color *= 1.0 - 0.20 * smoothstep(0.42, 0.85, length(at - 0.5) * 1.15);
    fragment_color = vec4(color, 1.0);
}
"""


def _make(fragment: str) -> Shader:
    return Shader.make(Shader.SL_GLSL, _VERTEX, fragment)


corners_shader = _make(_CORNERS)
bright_shader = _make(_BRIGHT)
blur_shader = _make(_BLUR)
finish_shader = _make(_FINISH)
