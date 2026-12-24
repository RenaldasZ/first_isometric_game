"""How surfaces react to light. This code runs on the graphics card and is written in GLSL.

All surfaces share the same sun, sky light and shadows. Each one only decides its own color,
bumps and shine in a small `surface` function.
"""
from panda3d.core import Shader, ShaderAttrib

_VERTEX = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelViewMatrix;
uniform mat4 p3d_ModelMatrix;
uniform float osg_FrameTime;
uniform struct {
    vec4 position;
    vec3 color;
    sampler2DShadow shadowMap;
    mat4 shadowViewMatrix;
} p3d_LightSource[1];

in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec4 p3d_Color;
%(inputs)s

out vec3 world_position;
out vec3 world_normal;
out vec4 vertex_color;
out vec4 shadow_position;

void main() {
    vec4 position = p3d_Vertex;
    vec3 normal = p3d_Normal;
    %(change)s
    world_position = (p3d_ModelMatrix * position).xyz;
    world_normal = normalize(mat3(p3d_ModelMatrix) * normal);
    vertex_color = p3d_Color;
    shadow_position = p3d_LightSource[0].shadowViewMatrix * (p3d_ModelViewMatrix * position);
    gl_Position = p3d_ModelViewProjectionMatrix * position;
}
"""

_BONE_INPUTS = """
uniform mat4 p3d_TransformTable[100];
in vec4 transform_weight;
in uvec4 transform_index;
"""
_BEND_BY_BONES = """
    mat4 bones = p3d_TransformTable[transform_index.x] * transform_weight.x
               + p3d_TransformTable[transform_index.y] * transform_weight.y
               + p3d_TransformTable[transform_index.z] * transform_weight.z
               + p3d_TransformTable[transform_index.w] * transform_weight.w;
    position = bones * position;
    normal = mat3(bones) * normal;
"""
# The alpha of a blade's or leaf's color says how far that point bends in the wind.
_SWAY = """
    float wind = sin(osg_FrameTime * 1.7 + position.x * 0.6 + position.z * 0.4);
    position.xz += vec2(0.05, 0.03) * wind * p3d_Color.a;
"""

_FRAGMENT = """#version 150
uniform struct {
    vec4 position;
    vec3 color;
    sampler2DShadow shadowMap;
    mat4 shadowViewMatrix;
} p3d_LightSource[1];
uniform float osg_FrameTime;
uniform mat4 p3d_ViewMatrix;
uniform sampler2D noise_map;

in vec3 world_position;
in vec3 world_normal;
in vec4 vertex_color;
in vec4 shadow_position;
out vec4 fragment_color;

const vec3 TO_SUN = normalize(vec3(-1.0, 2.0, -0.6));  // opposite of SUN_DIRECTION in light.py
const vec3 TO_CAMERA = normalize(vec3(0.612, 0.5, -0.612));
const vec3 SUN = vec3(1.0, 0.90, 0.74) * 2.5;
const vec3 SKY = vec3(0.42, 0.56, 0.78) * 0.85;
const vec3 GROUND = vec3(0.40, 0.33, 0.22) * 0.55;

float hash(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}

// Both read the picture made in noise_map.py.
float clouds(vec2 p) { return texture(noise_map, p / 32.0).r; }
float noise(vec2 p) { return texture(noise_map, p / 32.0).g; }

struct Surface {
    vec3 color;
    vec3 normal;
    float shine;      // 0 = matte
    float sharpness;  // how small and sharp the highlight is
    float opacity;
};

%(surface)s

float sunlight(vec3 normal) {
    vec3 p = shadow_position.xyz / shadow_position.w;
    p.z -= 0.0006;
    float turn = hash(gl_FragCoord.xy) * 6.283;
    float light = 0.0;
    for (int i = 0; i < 8; i++) {
        float angle = turn + float(i) * 2.4;
        vec2 offset = vec2(cos(angle), sin(angle)) * sqrt((float(i) + 0.5) / 8.0) * 0.0009;
        light += texture(p3d_LightSource[0].shadowMap, vec3(p.xy + offset, p.z));
    }
    bool is_outside = any(lessThan(p.xy, vec2(0))) || any(greaterThan(p.xy, vec2(1)));
    return is_outside ? 1.0 : light / 8.0;
}

void main() {
    // Shadows are drawn from the sun's view. Only shapes matter there, so skip all the colors.
    vec3 view = vec3(p3d_ViewMatrix[0][2], p3d_ViewMatrix[1][2], p3d_ViewMatrix[2][2]);
    if (abs(dot(normalize(view), TO_CAMERA)) < 0.9) {
        fragment_color = vec4(1.0);
        return;
    }

    Surface s = surface();
    vec3 n = normalize(s.normal);
    float sun = max(dot(n, TO_SUN), 0.0) * sunlight(n);

    vec3 light = SUN * sun + mix(GROUND, SKY, n.y * 0.5 + 0.5);
    vec3 half_way = normalize(TO_SUN + TO_CAMERA);
    float highlight = pow(max(dot(n, half_way), 0.0), s.sharpness) * s.shine;
    float rim = pow(1.0 - max(dot(n, TO_CAMERA), 0.0), 4.0) * s.shine;
    vec3 color = s.color * light + SUN * highlight * step(0.001, sun) * sun + SKY * rim;

    // Film-like contrast, then conversion to screen colors.
    color *= 0.46;
    color = (color * (2.51 * color + 0.03)) / (color * (2.43 * color + 0.59) + 0.14);
    fragment_color = vec4(pow(clamp(color, 0.0, 1.0), vec3(1.0 / 2.2)), s.opacity);
}
"""

_PLAIN = """
uniform vec4 p3d_ColorScale;
uniform float shine;
Surface surface() {
    vec3 color = pow(vertex_color.rgb * p3d_ColorScale.rgb, vec3(2.2));
    return Surface(color, world_normal, shine, 40.0, 1.0);
}
"""

# Character vertex color: red = height on the body from 0 to 1, green = how much it belongs to an arm.
_CHARACTER = """
Surface surface() {
    float height = vertex_color.r;
    float soft = max(fwidth(height), 0.0005);
    float is_body = 1.0 - smoothstep(0.4, 0.6, vertex_color.g);
    float cloth = smoothstep(0.372 - soft, 0.372 + soft, height)
                * (1.0 - smoothstep(0.575 - soft, 0.575 + soft, height)) * is_body;
    float middle = smoothstep(0.380 - soft, 0.380 + soft, height)
                 * (1.0 - smoothstep(0.560 - soft, 0.560 + soft, height));

    vec3 skin = vec3(0.56, 0.27, 0.145);
    vec3 dressed = mix(vec3(0.75, 0.46, 0.10), vec3(0.018, 0.13, 0.22), middle);  // gold trim, blue
    return Surface(mix(skin, dressed, cloth), world_normal, mix(0.10, 0.04, cloth), 18.0, 1.0);
}
"""

_STONE = """
Surface surface() {
    vec3 p = world_position;
    float grain = clouds(p.xz * 5.0 + p.y * 4.0);
    vec3 color = pow(vertex_color.rgb, vec3(2.2)) * (0.55 + 0.8 * grain);
    vec3 bump = vec3(noise(p.xy * 14.0) - 0.5, 0.0, noise(p.zy * 14.0) - 0.5) * 0.35;
    return Surface(color, world_normal + bump, 0.03, 12.0, 1.0);
}
"""

_BLADE = """
Surface surface() {
    vec3 color = pow(vertex_color.rgb, vec3(2.2));
    return Surface(color, vec3(world_normal.x * 0.3, 1.0, world_normal.z * 0.3), 0.0, 1.0, 1.0);
}
"""

_LEAF = """
uniform float opacity;
Surface surface() {
    vec3 color = pow(vertex_color.rgb, vec3(2.2));
    return Surface(color, world_normal + vec3(0.0, 0.35, 0.0), 0.03, 12.0, opacity);
}
"""

# Terrain vertex color: red = how grassy, green = how wet.
_TERRAIN = """
Surface surface() {
    vec2 p = world_position.xz;
    float large = clouds(p * 0.35);
    float fine = clouds(p * 6.0) * 0.55 + clouds(p.yx * 19.0) * 0.45;

    vec3 sand = mix(vec3(0.50, 0.37, 0.21), vec3(0.68, 0.54, 0.34), large);
    sand *= 0.86 + 0.28 * fine;
    vec3 grass = mix(vec3(0.075, 0.105, 0.030), vec3(0.19, 0.20, 0.065), clouds(p * 0.9 + 4.0));
    grass *= 0.35 + 0.75 * clouds(p * vec2(9.0, 11.0)) + 0.55 * clouds(p.yx * 27.0);

    float is_grass = smoothstep(0.40, 0.60, vertex_color.r + (fine - 0.5) * 0.7);
    vec3 color = mix(sand, grass, is_grass);
    color *= mix(1.0, 0.5, vertex_color.g);

    float e = 0.03;
    float here = clouds(p * 5.0);
    vec2 slope = vec2(clouds((p + vec2(e, 0)) * 5.0) - here, clouds((p + vec2(0, e)) * 5.0) - here);
    vec3 normal = world_normal - vec3(slope.x, 0.0, slope.y) * 2.2;
    return Surface(color, normal, vertex_color.g * 0.12, 30.0, 1.0);
}
"""

# Water vertex color: red = depth, 0 at the shore and 1 in the open sea.
_WATER = """
float waves(vec2 p) {
    float t = osg_FrameTime;
    return noise(p * 0.8 + vec2(t * 0.35, t * 0.20)) * 0.6
         + noise(p * 2.1 - vec2(t * 0.50, t * 0.25)) * 0.28
         + noise(p * 5.0 + vec2(t * 0.70, -t * 0.60)) * 0.12;
}

Surface surface() {
    vec2 p = world_position.xz;
    float depth = vertex_color.r;
    float e = 0.06;
    float here = waves(p);
    vec2 slope = vec2(waves(p + vec2(e, 0)) - here, waves(p + vec2(0, e)) - here) / e;
    vec3 normal = vec3(-slope.x * 0.30, 1.0, -slope.y * 0.30);

    vec3 color = mix(vec3(0.05, 0.36, 0.36), vec3(0.008, 0.10, 0.17), smoothstep(0.0, 0.8, depth));
    color *= 0.8 + 0.4 * here;

    float surf = sin(depth * 34.0 + osg_FrameTime * 1.1 + here * 5.0) * 0.5 + 0.5;
    float foam = smoothstep(0.24, 0.0, depth) * smoothstep(0.45, 0.85, surf * 0.6 + clouds(p * 3.0) * 0.6);
    foam = max(foam, smoothstep(0.035, 0.0, depth));
    color = mix(color, vec3(0.85, 0.90, 0.90), foam);

    float opacity = mix(0.45, 0.97, smoothstep(0.0, 0.45, depth));
    return Surface(color, normal, 0.30 * (1.0 - foam), 160.0, max(opacity, foam));
}
"""


def _make(surface: str, inputs: str = "", change: str = "") -> Shader:
    return Shader.make(
        Shader.SL_GLSL,
        vertex=_VERTEX % {"inputs": inputs, "change": change},
        fragment=_FRAGMENT % {"surface": surface},
    )


plain_shader = _make(_PLAIN)
stone_shader = _make(_STONE)
terrain_shader = _make(_TERRAIN)
water_shader = _make(_WATER)
blade_shader = _make(_BLADE, change=_SWAY)
leaf_shader = _make(_LEAF, change=_SWAY)

# Bending characters by their bones on the graphics card instead of the processor
# saves about 5 ms per frame for every character on screen.
character_shader = ShaderAttrib.make(
    _make(_CHARACTER, _BONE_INPUTS, _BEND_BY_BONES)
).setFlag(ShaderAttrib.F_hardware_skinning, True)
