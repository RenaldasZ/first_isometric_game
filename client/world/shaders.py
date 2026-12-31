"""How surfaces react to light. This code runs on the graphics card and is written in GLSL.

All surfaces share the same sun, sky light and shadows. Each one only decides its own color,
bumps and shine in a small `surface` function.
"""
from panda3d.core import Shader, ShaderAttrib

from client.world.terrain import WATER_LEVEL
from shared.world import GRID_HEIGHT, GRID_WIDTH

# The shape of a wave, see sea.py.
WAVE_STEEP = 0.9  # tiles from the dry land to the top of the wave
WAVE_OVER_LAND = 0.42  # how much the water rises at once to cover the land
WAVE_DEEPER = 0.38  # and how much more farther behind the front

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

out vec3 local_position;
out vec3 local_normal;
out vec3 world_position;
out vec3 world_normal;
out vec4 vertex_color;
out vec4 shadow_position;

void main() {
    vec4 position = p3d_Vertex;
    vec3 normal = p3d_Normal;
    local_position = position.xyz;
    local_normal = normal;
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
uniform float walking;  // 0 = standing, 1 = walking
"""
_FOLLOW_BONES = """
    mat4 bones = p3d_TransformTable[transform_index.x] * transform_weight.x
               + p3d_TransformTable[transform_index.y] * transform_weight.y
               + p3d_TransformTable[transform_index.z] * transform_weight.z
               + p3d_TransformTable[transform_index.w] * transform_weight.w;
    position = bones * position;
    normal = mat3(bones) * normal;
"""
_BEND_BY_BONES = _FOLLOW_BONES + """
    // Alpha of the cape says how loosely it hangs. Walking makes it fly back a little.
    if (abs(p3d_Color.b - 3.0 / 8.0) < 0.05) {
        float flutter = sin(osg_FrameTime * (2.0 + 5.0 * walking) + position.y * 5.0 + position.x * 4.0);
        position.z -= p3d_Color.a * (0.03 * flutter * (1.0 + walking) + 0.16 * walking);
    }
"""
# Blades of grass only grow where the picture of the island says so.
_GROW_INPUTS = """
uniform sampler2D grass_map;
uniform vec2 map_start;
uniform vec2 map_size;
uniform vec3 hill;  // y on the map where it begins, y where it ends, and its height; see hill_height in shared/crete.py
"""
_GROW = """
    vec2 place = (p3d_ModelMatrix * position).xz;
    float grassy = textureLod(grass_map, (vec2(place.x, -place.y) - map_start) / map_size, 0.0).r;
    float grown = smoothstep(p3d_Color.g - 0.05, p3d_Color.g + 0.25, grassy);
    position.y = position.y * grown - (grown > 0.01 ? 0.05 * (1.0 - grown) : 9.0);  // the rest hides under the ground
    position.y += hill.z * smoothstep(0.0, 1.0, (hill.x + place.y) / (hill.x - hill.y));
"""
# The alpha of a blade's or leaf's color says how far that point bends in the wind.
_SWAY = """
    float wind = sin(osg_FrameTime * 1.7 + position.x * 0.6 + position.z * 0.4);
    position.xz += vec2(0.05, 0.03) * wind * p3d_Color.a;
"""
# Under water everything moves slowly and far, first to one side and then to the other.
_FLOW = """
    vec2 at = (p3d_ModelMatrix * position).xz;
    float swell = sin(osg_FrameTime * 0.9 + at.x * 0.35 - at.y * 0.25) + 0.4 * sin(osg_FrameTime * 2.1 + at.x * 1.3 + at.y * 0.9);
    position.xyz += transpose(mat3(p3d_ModelMatrix)) * vec3(0.17, -0.03 * abs(swell), 0.10) * swell * p3d_Color.a * p3d_Color.a;
"""

# The tail of a dolphin goes up and down, and the head almost does not. In a turn the whole body bends.
_SWIM_INPUTS = """
uniform vec3 swim;  // where the beat of the tail is now, how strong it is, and how much the body bends to the side
uniform float body_length;
"""
_SWIM = """
    float along = 0.5 - position.z / body_length;  // 0 = the nose, 1 = the tail
    float strong = swim.y * (0.012 + 0.19 * along * along * along);
    float beat = swim.x - 3.6 * along;
    position.y += strong * sin(beat);
    position.x += swim.z * (along - 0.35) * (along - 0.35);
    normal.z += normal.y * strong * cos(beat) * 3.6 / body_length;
"""

_FRAGMENT = """#version 150
uniform struct {
    vec4 position;
    vec3 color;
    sampler2DShadow shadowMap;
    mat4 shadowViewMatrix;
} p3d_LightSource[1];
uniform float osg_FrameTime;
uniform vec4 p3d_ColorScale;  // the color of the whole object; its alpha makes it see-through
uniform mat4 p3d_ViewMatrix;
uniform sampler2D noise_map;
uniform sampler2D grass;
uniform sampler2D grass_bumps;
uniform sampler2D sand;
uniform sampler2D sand_bumps;
uniform sampler2D stone;
uniform sampler2D stone_bumps;
uniform sampler2D wood;
uniform sampler2D wood_bumps;

in vec3 local_position;
in vec3 local_normal;
in vec3 world_position;
in vec3 world_normal;
in vec4 vertex_color;
in vec4 shadow_position;
out vec4 fragment_color;

const vec3 TO_CAMERA = normalize(vec3(0.612, 0.5, -0.612));
const vec3 SUN = vec3(1.0, 0.90, 0.74) * 2.5;
const vec3 SKY = vec3(0.42, 0.56, 0.78) * 0.85;
const vec3 GROUND = vec3(0.40, 0.33, 0.22) * 0.55;
uniform vec3 to_light;    // where the sun or the moon is; these four come from light.py
uniform vec3 light_tint;  // 1 at noon
uniform vec3 sky_tint;
uniform float burning;    // 0 = water has put out the campfire, and the lamp in the house too, see campfire.py
uniform float lamps;      // how strongly the campfire and the window of the house shine
uniform vec3 fire_place;     // every place has its own fire and window, see light.py
uniform vec4 fire_light;     // its color, and how far it reaches
uniform vec3 window_place;
uniform vec4 window_light;
uniform vec2 land;        // how wide and high the map of this place is
uniform vec3 lantern_place;  // the lantern of Aithra, see lantern.py
uniform vec3 lantern_light;  // black = there is none
uniform float walled;        // 1 = the walls of the labyrinth stop the light of lamps, see wall_map.py
uniform sampler2D wall_map;  // how far the nearest wall is
uniform float storm;      // 0 = sunny, 1 = dark clouds; both numbers come from storm.py
uniform float lightning;  // 1 = a flash right now
uniform float mist;       // 0 = clear air, 1 = the land outside the map disappears in mist, as in the forest
uniform vec3 mist_color;
uniform float under_water;  // 1 = the whole place lies at the bottom of the sea
uniform vec3 seen_middle;   // the place that the camera looks at

vec3 shown_by_mouse(vec3 color, float flash) {
    return flash < 0.0 ? color * (1.0 - 0.35 * flash) - 0.012 * flash : mix(color, vec3(1.6, 0.5, 0.35), flash * 0.7);
}

float hash(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}

// Both read the picture made in noise_map.py.
float clouds(vec2 p) { return texture(noise_map, p / 32.0).r; }
float noise(vec2 p) { return texture(noise_map, p / 32.0).g; }

// Textures are stored in screen colors; light has to be calculated in real ones.
vec3 real_color(vec4 pixel) { return pow(pixel.rgb, vec3(2.2)); }

// Slow changes from place to place, the same for the ground and the grass that stands on it.
vec2 region(vec2 p) { return texture(noise_map, p * 0.6 / 32.0).rg; }

vec3 grass_tint(vec2 region) {  // from lush to dry
    return mix(vec3(1.32, 1.26, 1.21), vec3(2.24, 1.78, 1.55), region.r);
}

// Waves far above gather the sunlight into bright lines that run over the sea bottom.
float caustics(vec2 p) {
    float t = osg_FrameTime;
    p += 0.35 * vec2(noise(p * 0.7 + t * 0.10), noise(p.yx * 0.7 - t * 0.12));
    float first = 1.0 - abs(2.0 * noise(p * 1.05 + vec2(t * 0.16, t * 0.09)) - 1.0);
    float second = 1.0 - abs(2.0 * noise(p.yx * 1.45 - vec2(t * 0.13, t * 0.17)) - 1.0);
    return pow(first, 7.0) + 0.8 * pow(second, 7.0) + 2.0 * pow(first * second, 5.0);
}

struct Surface {
    vec3 color;
    vec3 normal;
    float shine;      // 0 = matte
    float sharpness;  // how small and sharp the highlight is
    float opacity;
};

// What some surfaces add to that; surface() may change these.
vec3 let_in = vec3(0.0);   // light goes this deep into skin and comes out again, red the deepest
float figure = 0.0;        // 1 = a living being: the bright ground around gives some light to its dark side
float metal = 0.0;         // 1 = its light is only a reflection of what is around, in its own color
float fuzz = 0.0;          // small threads that catch the light on the edges of cloth
vec3 strand = vec3(0.0);   // the way in which hair lies; it shines across that way

// Lean the surface as if it had these heights. No picture is needed: neighbor pixels tell the slope.
vec3 bumped(vec3 n, float height) {
    vec3 across = dFdx(world_position), up = dFdy(world_position);
    vec3 a = cross(up, n), b = cross(n, across);
    float size = dot(across, a);
    vec3 leaned = abs(size) * n - sign(size) * (dFdx(height) * a + dFdy(height) * b);
    return dot(leaned, leaned) > 0.0 ? normalize(leaned) : n;  // at a seam there may be no neighbors: a black dot
}

%(surface)s

float sunlight(vec3 normal) {
    vec3 p = shadow_position.xyz / shadow_position.w;
    p.z -= 0.0006;
    if (any(lessThan(p.xy, vec2(0))) || any(greaterThan(p.xy, vec2(1)))) return 1.0;
    float turn = hash(gl_FragCoord.xy) * 6.283;
    float light = 0.0;
    for (int i = 0; i < 8; i++) {
        // Most points are fully in the sun or fully in shadow: four checks are enough for them.
        if (i == 4 && (light < 0.01 || light > 3.99)) return light / 4.0;
        float angle = turn + float(i) * 2.4;
        vec2 offset = vec2(cos(angle), sin(angle)) * sqrt((float(i) + 0.5) / 8.0) * 0.0009;
        light += texture(p3d_LightSource[0].shadowMap, vec3(p.xy + offset, p.z));
    }
    return light / 8.0;
}

// The light of a small lamp: strong beside it, and nothing at all farther than `reach`.
vec3 lamplight(vec3 place, vec3 color, float reach, vec3 normal) {
    vec3 way = place - world_position;
    float away = length(way);
    float weaker = max(1.0 - pow(away / reach, 2.0), 0.0);
    return color * weaker * weaker / (0.6 + 0.30 * away * away) * max(dot(normal, way / away) * 0.75 + 0.25, 0.08 * walled);  // near walls give back some light
}

// 0 = a wall of the labyrinth stands between this point and the lamp.
float unhidden(vec3 lamp, vec3 normal) {
    if (walled == 0.0) return 1.0;
    vec2 start = world_position.xz + normal.xz * 0.12, way = lamp.xz - start;
    float far = length(way), gone = 0.0, nearest = 1.0;
    way /= max(far, 0.001);
    for (int i = 0; i < 26 && gone < far - 0.35; i++) {
        vec2 p = start + way * gone;
        float free = texture(wall_map, vec2(p.x, 40.0 + p.y) / 40.0).r * 1.5 - 0.5;
        nearest = min(nearest, free);
        if (nearest < -0.16) return 0.0;
        gone += max(free * 0.9, 0.09);
    }
    return smoothstep(-0.16, 0.01, nearest);  // a ray that only touches a corner still gives some light
}

void main() {
    // Shadows are drawn from the sun's view. Only shapes matter there, so skip all the colors.
    vec3 view = vec3(p3d_ViewMatrix[0][2], p3d_ViewMatrix[1][2], p3d_ViewMatrix[2][2]);
    if (abs(dot(normalize(view), TO_CAMERA)) < 0.9) {
        %(in_shadow)s
        fragment_color = vec4(1.0);
        return;
    }

    Surface s = surface();
    vec3 n = normalize(s.normal);
    float facing = dot(n, to_light), lit = sunlight(n);
    float sun = max(facing, 0.0) * lit;

    if (under_water > 0.0) sun *= 0.50 + 1.3 * caustics(world_position.xz - to_light.xz / to_light.y * world_position.y);

    float gloom = storm * mix(0.15, 1.0, smoothstep(0.25, 0.9, sky_tint.g));  // the night is dark enough without clouds
    vec3 sun_color = SUN * light_tint * mix(vec3(1.0), vec3(0.17, 0.21, 0.29), gloom);
    vec3 sky_color = SKY * sky_tint * mix(vec3(1.0), vec3(0.62, 0.62, 0.66), gloom);
    vec3 sun_in = max((facing + let_in) / (1.0 + let_in), 0.0) * lit;
    if (under_water > 0.0) sun_in = vec3(sun);
    vec3 light = sun_color * sun_in + mix(GROUND * sky_tint * (1.0 - 0.5 * gloom), sky_color, n.y * 0.5 + 0.5);
    light += vec3(0.75, 0.88, 1.15) * lightning * (0.4 + 1.6 * max(dot(n, to_light), 0.0));
    if (lamps > 0.0) {
        float flicker = under_water > 0.0 ? 1.0 : 0.86 + 0.28 * noise(vec2(osg_FrameTime * 2.5, 3.0));
        light += lamplight(fire_place, fire_light.rgb * lamps * burning * flicker, fire_light.a, n) * unhidden(fire_place, n);
        light += lamplight(window_place, window_light.rgb * lamps * burning, window_light.a, n) * unhidden(window_place, n);
    }
    if (lantern_light.r > 0.0) light += lamplight(lantern_place, lantern_light, 7.0 + 2.0 * walled, n) * unhidden(lantern_place, n);
    float toward_us = max(dot(n, TO_CAMERA), 0.0);
    light += figure * (sun_color * 0.13 + sky_color * 0.30) * (0.35 + 0.65 * toward_us);
    vec3 half_way = normalize(to_light + TO_CAMERA);
    float highlight = pow(max(dot(n, half_way), 0.0), s.sharpness) * s.shine;
    float edge = pow(1.0 - toward_us, 4.0);
    vec3 color = s.color * light + sun_color * highlight * step(0.001, sun) * sun * mix(vec3(1.0), s.color * 2.0, metal) + sky_color * edge * s.shine;
    color += s.color * light * fuzz * 0.7 * pow(1.0 - toward_us, 3.0);
    if (dot(strand, strand) > 0.0) {
        float across = dot(strand, half_way);
        color += (s.color * 2.2 + 0.03) * light * 0.45 * pow(max(1.0 - across * across, 0.0), 26.0) * (0.55 + 0.45 * lit);
    }
    if (metal > 0.0) {  // the sky above, the ground below, and a bright line between them
        float up = reflect(-TO_CAMERA, n).y;
        vec3 around = mix(GROUND * (sun_color * 0.45 + sky_tint), sky_color * 1.6, smoothstep(-0.15, 0.25, up));
        around += (sun_color * 0.35 + light * 0.5) * exp(-pow((up - 0.12) / 0.16, 2.0));
        color = mix(color, color * 0.45 + s.color * around * 1.35, metal);
    }

    if (mist > 0.0) {
        vec2 p = world_position.xz;
        float away = length(max(vec2(max(-p.x, p.x - land.x), max(p.y, -p.y - land.y)), 0.0));
        color = mix(color, mist_color, mist * (1.0 - exp(-pow(away / 11.0, 2.0))));
    }

    if (under_water > 0.0) {  // water swallows red light first, and what is far away is only a blue shadow
        float farther = dot(world_position.xz - seen_middle.xz, vec2(-0.7071, 0.7071));
        color = mix(color, mist_color, 1.0 - exp(-max(farther + 6.0, 0.0) / 22.0));
    }

    // Film-like contrast, then conversion to screen colors.
    color *= 0.46;
    color = (color * (2.51 * color + 0.03)) / (color * (2.43 * color + 0.59) + 0.14);
    fragment_color = vec4(pow(clamp(color, 0.0, 1.0), vec3(1.0 / 2.2)), s.opacity * p3d_ColorScale.a);
}
"""

_PLAIN = """
uniform float shine;
Surface surface() {
    vec3 color = pow(vertex_color.rgb * p3d_ColorScale.rgb, vec3(2.2));
    metal = smoothstep(0.42, 0.50, shine);
    return Surface(color, world_normal, shine, 40.0, 1.0);
}
"""

# Vertex color of the body: red = height from 0 to 1, green = how much it belongs to an arm, blue = 0.
# Hair and clothes come from tools/hero_outfit.py: blue = material, red = root to tip or top to bottom,
# green = a random or side position.
_CHARACTER = """
uniform vec3 skin_color;
uniform vec3 hair_color;
uniform vec3 cloth_color;
uniform vec3 mantle_color;  // cape and veil
uniform vec3 trim_color;
uniform vec3 eye_color;
uniform float trim_shine;  // gold shines, leather does not
uniform float flash;  // 1 right after being hit; below 0 = the mouse is over a friend
uniform float rough_skin;  // 0 = of a human, 1 = of a cyclops

// How far the skin of a cyclops stands out here: r = wrinkles and warts, from 0 to 1, g = big spots.
vec2 hide(vec2 p) {
    float warts = smoothstep(0.80, 0.97, noise(p * 21.0 + 7.0));
    return vec2(0.30 * noise(p * 48.0) + 0.70 * noise(p * vec2(11.0, 24.0)) + 0.9 * warts, clouds(p * 3.2));
}

// Linen: threads over and under each other. Far away they melt into one color.
float woven(vec2 p) {
    p *= 150.0;
    float seen = 1.0 - smoothstep(0.25, 0.9, max(length(dFdx(p)), length(dFdy(p))) / 3.14);
    return sin(p.x) * sin(p.y) * seen;
}

Surface surface() {
    figure = 1.0;
    float along = vertex_color.r;
    float material = floor(vertex_color.b * 8.0 + 0.5), smooth_edge = 1.0;
    vec3 n = normalize(world_normal);
    if (dot(n, TO_CAMERA) < 0.0 && material > 1.5) n = -n;  // the inside of thin cloth

    vec3 color;
    float shine = 0.05, sharpness = 18.0;
    if (material < 0.5) {  // skin
        // Hips and thighs are always under a skirt. In deep bends they would come out through the cloth.
        if (along > 0.43 && along < 0.565 && vertex_color.g < 0.3) discard;
        float tone = (clouds(local_position.xy * 1.3) + clouds(local_position.zy * 1.3)) * 0.5;
        color = skin_color * mix(vec3(0.86, 0.80, 0.78), vec3(1.12, 1.10, 1.08), tone);
        // Light shines through skin a little, so its edges look warm.
        color += skin_color * vec3(0.35, 0.10, 0.05) * pow(1.0 - max(dot(n, TO_CAMERA), 0.0), 2.0);
        color = mix(color, skin_color * vec3(0.92, 0.45, 0.42), 1.0 - vertex_color.a);  // lips and cheeks
        color = mix(color, skin_color * 0.35 + hair_color * 0.35, 0.34 * min(vertex_color.b * 20.0, 1.0));  // stubble
        shine = 0.05 + 0.10 * noise(local_position.xy * 9.0);  // here dry, there a little oily
        let_in = vec3(0.42, 0.16, 0.09);
        float pores = noise(local_position.xy * 75.0) + noise(local_position.zy * 75.0);
        color *= 0.95 + 0.05 * pores;  // only a color: in low sun even small bumps look like scratches
        if (rough_skin > 0.0) {
            vec3 share = pow(abs(normalize(local_normal)), vec3(4.0));
            share /= share.x + share.y + share.z;
            vec3 p = local_position;
            vec2 skin = hide(p.zy) * share.x + hide(p.xz) * share.y + hide(p.xy) * share.z;
            color *= mix(1.0, 0.80 + 0.36 * skin.r, rough_skin);
            color = mix(color, color * vec3(0.80, 0.66, 0.58), rough_skin * smoothstep(0.42, 0.85, skin.g));
            n = bumped(n, skin.r * 0.0065 * rough_skin);
            shine = 0.16;
        }
    } else if (material > 7.5) {  // the skin of a lion: from black over brown and golden to white
        color = mix(vec3(0.012, 0.009, 0.008), vec3(0.066, 0.036, 0.018), smoothstep(0.0, 0.24, along));
        color = mix(color, vec3(0.37, 0.20, 0.07), smoothstep(0.24, 0.62, along));
        color = mix(color, vec3(0.58, 0.42, 0.24), smoothstep(0.62, 0.86, along));
        color = mix(color, vec3(0.80, 0.74, 0.60), smoothstep(0.86, 1.0, along));
        color *= (0.70 + 0.60 * vertex_color.g) * (0.80 + 0.40 * noise(local_position.xy * vec2(90.0, 30.0)));
    } else if (material > 6.5) {  // eyes: the white, the iris, a reflection and the black middle
        vec3 iris = mix(eye_color * 0.125, eye_color, smoothstep(0.0, 0.45, vertex_color.g));
        color = along < 0.25 ? vec3(0.46, 0.43, 0.40) : along < 0.75 ? iris : along < 0.95 ? vec3(0.85) : vec3(0.008);
        shine = along < 0.75 ? 0.06 : 0.0;
        sharpness = 60.0;
    } else if (material < 1.5) {  // hair
        color = hair_color * (0.45 + 0.55 * along) * (0.8 + 0.4 * vertex_color.g);
        strand = normalize(cross(n, vec3(n.z, 0.0, -n.x) + vec3(0.001)));
        shine = 0.05;
    } else if (material < 3.5) {  // skirt and cape, with a golden stripe near the lower edge
        float soft = max(fwidth(along), 0.002);
        float stripe = smoothstep(0.90 - soft, 0.90 + soft, along) * (1.0 - smoothstep(0.96 - soft, 0.96 + soft, along));
        vec3 cloth = material < 2.5 ? cloth_color * 1.5 : mantle_color * 0.9;
        float threads = texture(noise_map, local_position.xy * vec2(3.0, 0.6)).r;
        color = mix(cloth * (0.75 + 0.5 * threads), trim_color, stripe);
        if (material < 2.5) color *= 0.55 + 0.45 * vertex_color.g;  // the deep part of a fold is darker
        float weave = woven(local_position.xy);
        color *= 1.0 + 0.16 * weave;
        fuzz = 1.0;
    } else if (material > 4.5) {  // tunic and veil: cut off outside its edge, with a sewn border along it
        smooth_edge = clamp((along - 0.5) / max(fwidth(along), 0.0001) + 0.5, 0.0, 1.0);
        if (smooth_edge <= 0.0) discard;
        float threads = texture(noise_map, local_position.xy * vec2(3.0, 0.6)).r;
        color = mix(trim_color, (material < 5.5 ? cloth_color * 1.5 : mantle_color * 0.9) * (0.75 + 0.5 * threads), smoothstep(0.55, 0.57, along));
        color *= 0.55 + 0.45 * vertex_color.g;
        color *= 1.0 + 0.16 * woven(local_position.xy);
        fuzz = 1.0;
    } else {  // belt and pins
        color = trim_color;
        shine = trim_shine;
        metal = smoothstep(0.2, 0.4, trim_shine);
        sharpness = 40.0;
    }
    return Surface(shown_by_mouse(color, flash), n, shine, sharpness, smooth_edge);
}
"""

# Animals wear a picture. It comes from the model, see tools/boar_body.py.
_FUR_INPUTS = _BONE_INPUTS + """
in vec2 p3d_MultiTexCoord0;
out vec2 picture_place;
"""
_FUR = """
uniform sampler2D p3d_Texture0;
uniform vec4 bare_color;  // for teeth, which have no picture; its alpha says how much of it to use
uniform float flash;  // 1 right after being hit; below 0 = the mouse is over a friend
in vec2 picture_place;

Surface surface() {
    // The graphics card already turns the colors of this picture into real ones.
    vec3 color = mix(texture(p3d_Texture0, picture_place).rgb * 1.15, bare_color.rgb, bare_color.a);
    color = shown_by_mouse(color, flash);
    figure = 1.0;
    return Surface(color, world_normal, mix(0.05, 0.25, bare_color.a), mix(14.0, 50.0, bare_color.a), 1.0);
}
"""

_STONE = """
Surface surface() {
    // Put the texture on from three sides and blend them where the surface turns.
    vec3 p = world_position * 0.55;
    vec3 share = pow(abs(world_normal), vec3(4.0));
    share /= share.x + share.y + share.z;
    vec3 color = real_color(texture(stone, p.zy)) * share.x + real_color(texture(stone, p.xz)) * share.y
               + real_color(texture(stone, p.xy)) * share.z;
    vec2 bump_x = texture(stone_bumps, p.zy).rg - 0.5;
    vec2 bump_y = texture(stone_bumps, p.xz).rg - 0.5;
    vec2 bump_z = texture(stone_bumps, p.xy).rg - 0.5;
    vec3 bump = vec3(0.0, bump_x.y, bump_x.x) * share.x + vec3(bump_y.x, 0.0, bump_y.y) * share.y
              + vec3(bump_z, 0.0) * share.z;

    color *= pow(vertex_color.rgb, vec3(2.2)) * 2.1;
    color *= mix(0.45, 1.0, smoothstep(-0.25, 0.35, world_position.y));  // less light near the ground
    return Surface(color, world_normal + bump * 0.9, 0.04, 14.0, 1.0);
}
"""

# The walls of the labyrinth are high behind the player, and in front of the player only their feet are left.
_CUT_WALL = """
uniform vec3 watched;  // the middle of the player

// Every third tile is a corner, and between two corners the wall has one height, so that no slanting edges are seen.
float middle_of_wall(float at) {
    float tile = floor(at), corner = 3.0 * floor(tile / 3.0);
    return tile == corner ? tile + 0.5 : corner + 2.0;
}

bool is_cut_away() {
    vec2 inside = world_position.xz - world_normal.xz * 0.3;
    if (inside.x < 1.0 || inside.y > -1.0) return false;  // behind these two walls there is nothing to hide
    vec2 middle = vec2(middle_of_wall(inside.x), -middle_of_wall(-inside.y));
    float before = dot(middle - watched.xz, vec2(0.7071, -0.7071));  // how much nearer to the camera
    return world_position.y > mix(2.6, 0.34, smoothstep(-0.6, 0.0, before));
}
"""
_LABYRINTH_WALL = _CUT_WALL + _STONE.replace("{\n", """{
    if (is_cut_away()) discard;
    if (dot(world_normal, TO_CAMERA) < 0.0) return Surface(vec3(0.0), vec3(0.0, 1.0, 0.0), 0.0, 1.0, 1.0);  // inside the wall
""", 1)

# For a stone that moves: the texture must not slide over it. home: where in the world it lies.
_LOOSE_STONE = "uniform vec3 home;\n" + _STONE.replace(
    "vec3 p = world_position * 0.55;", "vec3 p = (local_position + home) * 0.55;"
).replace("pow(abs(world_normal), vec3(4.0))", "pow(abs(local_normal), vec3(4.0))")

# The grain runs up along the shape itself, so it moves together with it.
_WOOD = """
uniform float grain_size;
Surface surface() {
    vec3 p = local_position / grain_size;
    vec2 at = abs(local_normal.x) > abs(local_normal.z) ? p.zy : p.xy;
    at.y *= 0.35;
    vec3 color = real_color(texture(wood, at)) * pow(vertex_color.rgb, vec3(2.2)) * 4.0;
    vec2 bump = texture(wood_bumps, at).rg - 0.5;
    vec3 across = normalize(cross(world_normal, vec3(0.01, 1.0, 0.02)));
    return Surface(color, world_normal + across * bump.x * 0.9, 0.05, 14.0, 1.0);
}
"""
_BLADE = """
Surface surface() {
    // A very small copy of the grass texture has only its average color, without single blades.
    vec2 p = world_position.xz;
    vec3 color = real_color(textureLod(grass, p / 2.6, 7.0)) * grass_tint(region(p)) * vertex_color.r * 2.1;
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

# The trees of the forest open up around the player: their leaves become few, and trunks see-through like a net.
_OPENING = """
uniform vec3 watched;  // the middle of the player

// 1 = nothing between the camera and the player, 0 = right in front of the player.
float kept(vec2 size) {
    vec3 way = world_position - watched;
    if (dot(way, TO_CAMERA) < 0.6) return 1.0;
    vec2 seen = vec2(dot(way, vec3(0.7071, 0.0, 0.7071)), dot(way, vec3(-0.3536, 0.8660, 0.3536)));
    return smoothstep(0.70, 1.12, length(seen / size));
}
"""
# A twig or a bush on a small sheet, see sprays.py. The color of a vertex says how bright it is there; 0.5 = as in the picture.
_SPRAY_INPUTS = """
in vec2 p3d_MultiTexCoord0;
out vec2 picture_place;
"""
_SPRAY = """
uniform sampler2D plants;
uniform sampler2D plants_bumps;
uniform float opacity;
in vec2 picture_place;

float covered() {
    // From far away thin leaves would melt into air, so there they are a little thicker.
    float size = max(length(dFdx(picture_place)), length(dFdy(picture_place))) * 2048.0;
    return texture(plants, picture_place).a * (1.0 + 0.12 * clamp(log2(max(size, 1.0)), 0.0, 3.0));
}

Surface surface() {
    float there = covered();
    float smooth_edge = clamp((there - 0.45) / max(fwidth(there), 0.02) + 0.5, 0.0, 1.0);
    if (smooth_edge < 0.05) discard;
    vec3 color = real_color(texture(plants, picture_place)) * vertex_color.rgb * 2.0;
    // Every leaf looks its own way. The picture says how, from the sheet; the crown as a whole is still round.
    vec3 leaf = texture(plants_bumps, picture_place).rgb * 2.0 - 1.0;
    vec3 a = dFdx(world_position), b = dFdy(world_position);
    vec2 c = dFdx(picture_place), d = dFdy(picture_place);
    vec3 right = a * d.y - b * c.y, up = b * c.x - a * d.x;
    float turned = c.x * d.y - d.x * c.y < 0.0 ? -1.0 : 1.0;
    vec3 n = world_normal;
    if (dot(right, right) > 0.0 && dot(up, up) > 0.0) n = normalize(world_normal + 0.75 * turned * (normalize(right) * leaf.x + normalize(up) * leaf.y));
    let_in = vec3(0.30, 0.38, 0.14);  // the sun shines through leaves
    return Surface(color, n, 0.07, 18.0, opacity * smooth_edge);
}
"""
_SPRAY_CROWN = _OPENING + _SPRAY.replace("opacity * smooth_edge", "opacity * smooth_edge * open").replace("    float there = covered();", """    float open = kept(vec2(5.2, 3.6));
    if (open < 0.05) discard;
    float there = covered();""", 1)
_TRUNK = _OPENING + _WOOD.replace("{\n", """{
    // Branches go away together with their leaves. The trunk stays, because players have to walk around it.
    float stays = mix(max(kept(vec2(1.5, 1.6)), 0.25), kept(vec2(5.2, 3.6)), smoothstep(1.0, 3.2, local_position.y));
    if (stays < 0.05) discard;
""", 1).replace(", 1.0);", ", stays);", 1)

# The pillars of the cave do not hide the player either.
_PILLAR = _OPENING + _LOOSE_STONE.replace("Surface surface() {\n", """Surface surface() {
    if (hash(gl_FragCoord.xy) > max(kept(vec2(1.3, 1.5)), 0.30)) discard;
""", 1)

# Painted columns do the same.
_COLUMN = _OPENING + _PLAIN.replace("Surface surface() {\n", """Surface surface() {
    if (hash(gl_FragCoord.xy) > max(kept(vec2(1.1, 1.5)), 0.25)) discard;
""", 1)

# Terrain vertex color: red = how grassy, green = how wet, blue = 0 for sand, 1 for dark earth.
_TERRAIN = """
// Reading textures takes the most time here, so every point only reads those it shows.
// Inside an `if` the graphics card must be told how big a pixel is on the ground: `across` and `down`.
vec3 ground_color(sampler2D picture, vec2 p, float size, float choice, vec2 across, vec2 down) {
    // The same texture at two sizes and angles, so nobody notices that it repeats.
    const mat2 TURN = mat2(0.8, 0.6, -0.6, 0.8);
    float large = size * 1.7;
    vec3 color = vec3(0.0);
    if (choice < 1.0) color += (1.0 - choice) * real_color(textureGrad(picture, p / size, across / size, down / size));
    if (choice > 0.0) color += choice * real_color(textureGrad(picture, TURN * p / large, TURN * across / large, TURN * down / large));
    return color;
}

Surface surface() {
    vec2 p = world_position.xz;
    vec2 across = dFdx(p), down = dFdy(p);
    vec2 here = region(p);
    float choice = smoothstep(0.35, 0.65, here.g);

    // Grass grows into the sand in small tufts, not along a straight line.
    float tufts = clouds(p * 3.0) * 0.6 + clouds(p.yx * 11.0) * 0.4;
    float grown = vertex_color.r + (tufts - 0.5) * 0.9;
    float is_grass = smoothstep(0.42, 0.58, grown);
    // Near the grass the sand is darker: earth, roots and the shade of the blades. Dry blades grow at the edge.
    float near_grass = smoothstep(0.16, 0.44, grown), at_edge = 1.0 - smoothstep(0.50, 0.74, grown);

    vec3 color = vec3(0.0);
    vec2 bump = vec2(0.0);
    if (is_grass < 1.0) {
        color += (1.0 - is_grass) * ground_color(sand, p, 3.2, choice, across, down) * mix(0.66, 1.02, here.r) * mix(vec3(1.0), vec3(0.60, 0.53, 0.42), near_grass);
        bump += (1.0 - is_grass) * 0.75 * (textureGrad(sand_bumps, p / 3.2, across / 3.2, down / 3.2).rg - 0.5);
    }
    if (is_grass > 0.0) {
        color += is_grass * ground_color(grass, p, 2.6, choice, across, down) * grass_tint(here) * mix(vec3(1.0), vec3(1.25, 1.02, 0.80), at_edge);
        bump += is_grass * 0.5 * (textureGrad(grass_bumps, p / 2.6, across / 2.6, down / 2.6).rg - 0.5);
    }
    color *= mix(vec3(1.0), vec3(0.27, 0.235, 0.19), vertex_color.b * (1.0 - is_grass));
    color *= mix(1.0, 0.5, vertex_color.g);
    return Surface(color, world_normal + vec3(bump.x, 0.0, bump.y), vertex_color.g * 0.12, 30.0, 1.0);
}
"""

# The sand under water: slow currents have laid it in small waves.
_SEABED = _TERRAIN.replace("    return Surface(", """    float ripple = p.y * 13.0 + p.x * 3.0 + 6.0 * clouds(p * 0.5) + 2.0 * noise(p * 0.9);
    float is_smooth = smoothstep(0.35, 0.62, clouds(p.yx * 0.45 + 7.0));
    bump += vec2(0.06, 0.26) * cos(ripple) * is_smooth;
    color *= 1.0 + 0.10 * sin(ripple) * is_smooth;
    return Surface(""", 1)

# The shape of the water, the same as in sea.py. In both, `along` is the way of the wave: from the corner (0, 0).
_SEA = """
uniform vec4 tide;  // ebb, front, sea_front, ring; see Tide in sea.py
uniform vec2 wave;  // crest, swell
uniform vec3 second;  // the front, crest and swell of the second wave

float curve(float across) { return 1.5 * sin(across * 0.35 + 1.0) + 0.8 * sin(across * 0.9) + 0.3 * sin(across * 2.1 + 2.0); }

float inland(vec2 p) { return min(min(p.x, %(width)s.0 - p.x), min(-p.y, %(height)s.0 + p.y)); }  // negative outside the map

// How far behind the front of the wave this place is: x = the one from the far corner, y = the one from other shores.
vec2 behind_front(vec2 p) {
    float along = (p.x - p.y) * 0.7071, across = (p.x + p.y) * 0.7071;
    return vec2(tide.y + curve(across) - along, min(tide.z + curve(across) - along, tide.w + 0.5 * curve(across) - inland(p)));
}

float behind_second(vec2 p) { return second.x + curve((p.x + p.y) * 0.7071 + 4.0) - (p.x - p.y) * 0.7071; }

float rise_of(float behind, float crest, float swell) {
    if (behind <= 0.0) return 0.0;
    float body = swell * (%(over_land)s + %(deeper)s * min(behind / 9.0, 1.0));
    return smoothstep(0.0, %(steep)s, behind) * (body + crest * exp(-behind / 2.6));
}

float rise(float behind, float crest) { return rise_of(behind, crest, wave.y); }
float second_rise(float behind) { return rise_of(behind, second.y, second.z); }

float sea_height(vec2 p) {
    vec2 behind = behind_front(p);
    float on_land = smoothstep(-7.0, -1.0, inland(p));
    float rises = max(rise(behind.x, wave.x) * on_land, rise(behind.y, wave.x * mix(1.0, 0.4, on_land)));
    rises = max(rises, second_rise(behind_second(p)));
    return %(level)s - tide.x * (1.0 - smoothstep(0.0, %(steep)s, max(behind.x, behind.y))) + rises;
}
""" % {
    "width": GRID_WIDTH, "height": GRID_HEIGHT, "level": WATER_LEVEL,
    "steep": WAVE_STEEP, "over_land": WAVE_OVER_LAND, "deeper": WAVE_DEEPER,
}

# Water vertex color: red = height of the ground under it, green = 1 in the open sea, blue = 1 in a stream.
_WATER = _SEA + """
uniform vec3 whirl;  // x and z of its middle, and how much is cut out for it, see whirlpool.py
float waves(vec2 p) {
    float t = osg_FrameTime;
    return noise(p * 0.8 + vec2(t * 0.35, t * 0.20)) * 0.6
         + noise(p * 2.1 - vec2(t * 0.50, t * 0.25)) * 0.28
         + noise(p * 5.0 + vec2(t * 0.70, -t * 0.60)) * 0.12;
}

Surface surface() {
    vec2 p = world_position.xz;
    float over_ground = world_position.y - vertex_color.r;
    if (over_ground <= 0.0 || distance(p, whirl.xy) < whirl.z) discard;
    float depth = max(clamp(over_ground / 1.6, 0.0, 1.0), vertex_color.g * smoothstep(0.0, 0.3, over_ground));
    float e = 0.06;
    float here = waves(p);
    vec2 slope = vec2(waves(p + vec2(e, 0)) - here, waves(p + vec2(0, e)) - here) / e;
    vec3 normal = vec3(-slope.x * 0.30, 1.0, -slope.y * 0.30);

    // In a flood the water is not flat, and its front is white.
    float broken = 0.0, steep = 0.0;
    if (wave.y > 0.0) {
        float level = sea_height(p);
        normal.xz -= vec2(sea_height(p + vec2(0.2, 0.0)) - level, sea_height(p + vec2(0.0, 0.2)) - level) / 0.2;
        vec2 behind = behind_front(p);
        float near = max(behind.x - 30.0 * smoothstep(-1.0, -7.0, inland(p)), behind.y);
        if (behind_second(p) > 0.0 && second.z > 0.0) near = behind_second(p);
        bool is_ahead = near <= 0.0;  // the wave has not come here yet
        near = max(near, 0.0);
        float edge = 0.45 * noise(p * 4.0 + osg_FrameTime * 0.6);
        if (!is_ahead && near < edge && over_ground < 0.35 && vertex_color.r > -0.3) discard;  // its lower edge is torn
        // Behind it foam lies on the water like a net that slowly tears.
        vec2 q = p + 0.35 * vec2(noise(p * 1.3 + osg_FrameTime * 0.3), noise(p.yx * 1.3 - osg_FrameTime * 0.3));
        float net = max(1.0 - 7.0 * abs(noise(q * 1.6) - 0.5), 0.7 - 7.0 * abs(noise(q * 3.7 + 5.0) - 0.5));
        net = clamp(net, 0.0, 1.0) * smoothstep(0.25, 0.65, clouds(p * 0.9 + 3.0) + 0.5 * exp(-near / 4.0)) * exp(-near / 12.0);
        // On its steep side the water falls down in stripes.
        float across = (p.x + p.y) * 0.7071;
        float stripes = noise(vec2(across * 2.6, over_ground * 0.9 + osg_FrameTime * 1.5)) * 0.6 + noise(vec2(across * 8.0, over_ground * 1.8 + osg_FrameTime * 2.4)) * 0.4;
        steep = is_ahead ? 0.0 : smoothstep(1.1, 0.7, near);
        float top = exp(-pow((near - 1.3) / 0.55, 2.0)), foot = exp(-over_ground / 0.18);
        float white = smoothstep(0.50, 0.85, stripes + 0.50 * top + 0.45 * foot) * smoothstep(3.2, 1.2, near);
        broken = is_ahead ? 0.0 : max(net * 0.8, white) * wave.y;
        normal = mix(normal, vec3((stripes - 0.5) * 2.5 - 0.3, 1.0, (stripes - 0.5) * 2.5), 0.75 * steep);  // rough, not like a wall
    }

    vec3 color = mix(vec3(0.05, 0.36, 0.36), vec3(0.008, 0.10, 0.17), smoothstep(0.0, 0.8, depth));
    color = mix(color, vec3(0.050, 0.075, 0.045), vertex_color.b);
    color *= 0.8 + 0.4 * here;
    if (wave.y > 0.0) color += vec3(0.02, 0.10, 0.10) * max(smoothstep(0.5, 2.0, over_ground) * (1.0 - vertex_color.g), steep);  // light shines through a high wave
    color *= mix(0.25, 1.0, smoothstep(0.25, 0.9, sky_tint.g));  // the sea mirrors the sky, and that is dark at night

    float surf = sin(depth * 34.0 + osg_FrameTime * 1.1 + here * 5.0) * 0.5 + 0.5;
    float foam = smoothstep(0.24, 0.0, depth) * smoothstep(0.45, 0.85, surf * 0.6 + clouds(p * 3.0) * 0.6);
    foam = max(max(foam, smoothstep(0.035, 0.0, depth)), broken);
    foam *= 1.0 - 0.8 * vertex_color.b;
    color = mix(color, vec3(0.85, 0.90, 0.90), foam);

    // Slopes that lean to us mirror the bright sky, and the smallest of them flash in the sun.
    float open = (1.0 - foam) * (1.0 - vertex_color.b) * smoothstep(0.02, 0.25, depth);
    color += vec3(0.030, 0.062, 0.075) * smoothstep(0.02, 0.55, slope.x * 0.7071 - slope.y * 0.7071) * open;
    float t = osg_FrameTime;
    vec2 q = vec2(p.x + p.y, (p.x - p.y) * 1.9) * 0.7071;  // flashes are longer from side to side
    float flash = noise(q * 7.0 + vec2(t * 0.9, t * 0.5)) * noise(q * 11.0 - vec2(t * 0.7, t * 1.1));
    color += vec3(1.5, 1.4, 1.2) * smoothstep(0.60, 0.80, flash) * smoothstep(0.35, 0.75, here) * open;

    float opacity = mix(0.45, 0.97, smoothstep(0.0, 0.45, depth));
    return Surface(color, normal, 0.30 * (1.0 - foam), 160.0, max(opacity, foam));
}
"""

# A hole in the water that turns, see whirlpool.py. The shape lies flat, and this bends it.
_WHIRL_INPUTS = """
uniform vec4 whirl_size;  // tiles: its radius, how deep it is, how wide the hole is; and how much of it has grown

float whirl_height(float away) {
    float edge = 0.80 * whirl_size.x / whirl_size.z, flat_at = 1.0 / (1.0 + edge * edge);
    float r = away / whirl_size.z;
    return -whirl_size.y * max(1.0 / (1.0 + r * r) - flat_at, 0.0) / (1.0 - flat_at);
}
"""
_BEND_WHIRL = """
    float away = length(position.xz);
    float swell = 0.03 * sin(atan(position.z, position.x) * 3.0 + away * 9.0 + osg_FrameTime * 5.0) * smoothstep(0.1, 0.4, away) * smoothstep(1.0, 0.7, away);
    position.y = whirl_height(away * whirl_size.x) + swell * whirl_size.w;
"""
_WHIRL = _WHIRL_INPUTS + """
float streaks(float angle, float turns, float r) {
    // Long threads of foam that wind toward the middle. Two of them are mixed, so no seam is seen where the angle begins again.
    float around = angle / 6.2832, seam = smoothstep(0.0, 0.15, around) * smoothstep(1.0, 0.85, around);
    float one = noise(vec2(around * 9.0 + turns, r * 7.0)), other = noise(vec2(fract(around + 0.5) * 9.0 + turns + 31.0, r * 7.0));
    return mix(other, one, seam);
}

Surface surface() {
    vec2 p = local_position.xz * whirl_size.x;
    float r = length(p), t = osg_FrameTime;
    vec2 outward = p / max(r, 0.001);
    float e = 0.05, slope = (whirl_height(r + e) - whirl_height(max(r - e, 0.0))) / (2.0 * e);
    float angle = mod(atan(p.y, p.x) + 3.0 * log(r + 0.12) + t * 1.5, 6.2832);
    float fast = streaks(angle, 0.0, r * 0.55 + t * 0.35);
    float fine = streaks(mod(angle + 2.0 + t * 0.7, 6.2832), 17.0, r * 1.7 + t * 0.9);
    float line = fast * 0.65 + fine * 0.35;
    vec3 normal = normalize(vec3(-outward.x * slope, 1.0, -outward.y * slope) + vec3(line - 0.5, 0.0, fine - 0.5) * 0.9);

    float deep = clamp(-whirl_height(r) / max(whirl_size.y, 0.01), 0.0, 1.0);
    vec3 color = mix(vec3(0.010, 0.115, 0.180), vec3(0.020, 0.21, 0.24), smoothstep(0.02, 0.35, deep));
    color = mix(color, vec3(0.001, 0.008, 0.014), smoothstep(0.40, 0.95, deep));
    color *= 0.65 + 0.75 * line;
    float foam = smoothstep(0.56, 0.78, line + 0.10 * smoothstep(0.05, 0.4, deep)) * smoothstep(0.90, 0.35, deep) * smoothstep(1.0, 0.75, r / whirl_size.x);
    color = mix(color, vec3(0.80, 0.86, 0.88), foam * 0.85);
    color *= mix(0.25, 1.0, smoothstep(0.25, 0.9, sky_tint.g));
    return Surface(color, normal, 0.35 * (1.0 - foam) * (1.0 - deep), 90.0, smoothstep(1.0, 0.82, r / whirl_size.x));
}
"""

# The wave that a player calls, see water_ring.py. The shape lies flat, and this bends it: first the front side, hollow and
# steep, then the lip that falls forward, then the long back.
_RING_INPUTS = """
uniform vec3 ring;  // how far its front is, how high it is, and how much of it is left

const vec2 PROFILE[8] = vec2[8](
    vec2(0.45, -0.10), vec2(0.30, 0.0), vec2(0.02, 0.48), vec2(0.10, 0.90), vec2(-0.10, 1.0), vec2(-0.85, 0.52), vec2(-2.3, 0.02), vec2(-3.0, -0.05)
);

vec3 ring_point(float angle, float across) {
    float at = clamp(across, 0.0, 0.9999) * 5.0;
    int i = int(at) + 1;
    float t = at - floor(at);
    vec2 a = PROFILE[i - 1], b = PROFILE[i], c = PROFILE[i + 1], d = PROFILE[i + 2];
    vec2 place = 0.5 * (2.0 * b + (c - a) * t + (2.0 * a - 5.0 * b + 4.0 * c - d) * t * t + (3.0 * b - a - 3.0 * c + d) * t * t * t);
    // No two places of a real wave are the same height, and they change while it runs.
    float slow = 0.6 * sin(angle * 3.0 + 1.0 + ring.x * 0.9) + 0.4 * sin(angle * 7.0 + 4.0 - ring.x * 1.3);
    float quick = 0.6 * sin(angle * 17.0 + ring.x * 3.0) + 0.4 * sin(angle * 31.0 + 2.0 - ring.x * 5.0);
    float high = ring.y * (0.85 + 0.30 * slow + 0.13 * quick * smoothstep(0.1, 0.5, across));
    float far = ring.x * (1.0 + 0.05 * slow) + 0.05 * quick;
    float wide = min(ring.x * 0.42, 0.25 + 0.75 * ring.y);  // its back never reaches the player
    return vec3(cos(angle), 0.0, sin(angle)) * (far + place.x * wide) + vec3(0.0, place.y * high, 0.0);
}
"""
_BEND_RING = """
    float angle = atan(position.z, position.x), across = position.y;
    vec3 here = ring_point(angle, across);
    normal = normalize(cross(ring_point(angle, across + 0.01) - ring_point(angle, across - 0.01), ring_point(angle + 0.02, across) - here));
    position.xyz = here;
"""
_RING = """
uniform vec3 ring;

Surface surface() {
    float across = local_position.y;
    float angle = atan(local_position.z, local_position.x);
    vec2 around = vec2(cos(angle), sin(angle));
    float t = osg_FrameTime;
    vec2 p = world_position.xz;
    float stripes = noise(around * 9.0 + vec2(across * 2.5 - t * 1.6, t * 0.3)) * 0.6 + noise(around * 26.0 - vec2(t * 0.4, across * 6.0 - t * 2.2)) * 0.4;
    float patches = clouds(around * 3.5 + t * 0.25);  // here it has already broken, there it has not
    float lip = exp(-pow((across - 0.53) / 0.13, 2.0)), foot = exp(-across / 0.06);
    float foam = smoothstep(0.62, 0.88, stripes * 0.75 + lip * (0.15 + 0.85 * patches) + 0.35 * foot);
    vec2 q = p + 0.35 * vec2(noise(p * 1.3 + t * 0.3), noise(p.yx * 1.3 - t * 0.3));
    float net = max(1.0 - 7.0 * abs(noise(q * 1.8) - 0.5), 0.75 - 7.0 * abs(noise(q * 4.3 + 5.0) - 0.5));
    foam = max(foam, 0.85 * clamp(net, 0.0, 1.0) * smoothstep(0.58, 0.72, across));
    // Light shines through the thin top, and the thick foot is dark.
    vec3 color = mix(vec3(0.006, 0.085, 0.125), vec3(0.035, 0.30, 0.30), smoothstep(0.08, 0.50, across) * smoothstep(0.95, 0.55, across));
    color *= mix(0.30, 1.0, smoothstep(0.25, 0.9, sky_tint.g));  // it mirrors the sky, and that is dark at night
    color = mix(color, vec3(0.80, 0.87, 0.88) * (0.82 + 0.25 * stripes), foam);
    float thin = smoothstep(1.0, 0.62, across) * smoothstep(0.0, 0.05, across + 0.03 * stripes);
    float torn = smoothstep(1.0 - ring.z - 0.05, 1.0 - ring.z + 0.25, stripes * 0.9 + 0.1);
    vec2 bumps = vec2(noise(p * 6.0 + t * 1.2), noise(p.yx * 6.0 - t)) - 0.5 + 0.6 * (vec2(noise(p * 15.0 - t * 1.7), noise(p.yx * 15.0 + t * 1.5)) - 0.5);
    vec3 normal = normalize(world_normal.y < 0.0 ? -world_normal : world_normal);
    return Surface(color, normal + 0.7 * vec3(bumps.x, 0.0, bumps.y), 0.55 * (1.0 - foam), 110.0, mix(0.72, 0.94, foam) * thin * torn);
}
"""
# The ground after it: wet, with foam that slowly tears.
_WET = """
uniform vec3 wet;  // how far the water has come, from 0 to 1; how wet it still is; and the size in tiles

Surface surface() {
    vec2 p = world_position.xz;
    float far = length(local_position.xz);
    float edge = wet.x - far + 0.06 * (noise(p * 2.5) - 0.5);
    if (edge < 0.0) discard;
    vec2 q = p + 0.35 * vec2(noise(p * 1.3 + osg_FrameTime * 0.3), noise(p.yx * 1.3 - osg_FrameTime * 0.3));
    float net = max(1.0 - 7.0 * abs(noise(q * 1.6) - 0.5), 0.8 - 7.0 * abs(noise(q * 3.7 + 5.0) - 0.5));
    float foam = clamp(net, 0.0, 1.0) * smoothstep(0.30, 0.60, clouds(p * 0.9 + 3.0) + 0.5 * wet.y - 0.15) * wet.y;
    float soft = smoothstep(0.0, 0.05, edge) * smoothstep(1.0, 0.92, far);
    vec3 color = mix(vec3(0.03, 0.09, 0.09), vec3(0.85, 0.90, 0.90), foam);
    return Surface(color, vec3(0.0, 1.0, 0.0), 0.35 * (1.0 - foam), 90.0, soft * max(0.42 * smoothstep(0.0, 0.5, wet.y), 0.85 * foam));
}
"""

# Fire gives light instead of receiving it, so it does without the sun and has its own small shader.
_FIRE_VERTEX = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix;
in vec4 p3d_Vertex;
in vec2 p3d_MultiTexCoord0;
out vec2 place;

void main() {
    place = p3d_MultiTexCoord0;
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
}
"""
_FIRE_FRAGMENT = """#version 150
uniform sampler2D noise_map;
uniform float osg_FrameTime;
uniform float glow;  // 1 = the light on the ground around the fire, 0 = the flames
in vec2 place;  // x from -1 to 1, y from 0 to 1
out vec4 fragment_color;

float noise(vec2 p) { return texture(noise_map, p / 32.0).g; }

void main() {
    float t = osg_FrameTime;
    if (glow > 0.0) {
        float away = length(vec2(place.x, place.y * 2.0 - 1.0));
        float flicker = 0.75 + 0.5 * (noise(vec2(t * 2.5, 3.0)) - 0.5);
        fragment_color = vec4(1.0, 0.45, 0.10, 0.38 * glow * flicker * pow(max(1.0 - away, 0.0), 2.0));
        return;
    }
    vec2 p = place;
    p.x += (noise(vec2(p.x * 1.2, p.y * 2.0 - t * 2.6)) - 0.5) * 0.9 * p.y;
    float tongues = noise(vec2(p.x * 3.0 + 7.0, p.y * 2.2 - t * 3.4));
    float width = 0.85 * pow(1.0 - p.y, 0.75) * smoothstep(-0.15, 0.18, p.y);
    float heat = 1.0 - abs(p.x) / max(width, 0.001) + (tongues - 0.5) * 1.3 - p.y * 0.35;
    vec3 color = mix(vec3(0.85, 0.16, 0.02), vec3(1.0, 0.55, 0.08), smoothstep(0.05, 0.40, heat));
    color = mix(color, vec3(1.0, 0.90, 0.55), smoothstep(0.40, 0.85, heat));
    fragment_color = vec4(color, smoothstep(0.0, 0.22, heat) * 0.95);
}
"""

# Sunlight that falls through the leaves into misty air, see forest.py.
_LIGHT_SHAFT_FRAGMENT = """#version 150
uniform sampler2D noise_map;
uniform float osg_FrameTime;
in vec2 place;  // x from -1 to 1 across, y from 0 on the ground to 1 in the leaves
out vec4 fragment_color;

void main() {
    float soft = pow(max(1.0 - place.x * place.x, 0.0), 2.0) * smoothstep(0.02, 0.5, place.y) * smoothstep(1.0, 0.6, place.y);
    float dust = 0.55 + 0.9 * texture(noise_map, vec2(place.x * 0.05 + osg_FrameTime * 0.0035, place.y * 0.09 - osg_FrameTime * 0.002)).g;
    fragment_color = vec4(1.0, 0.93, 0.70, 0.12 * soft * dust);
}
"""

# Small pieces that fly out of one place, see effects.py. Their light does not depend on the sun,
# only on how dark the storm is.
_BURST_VERTEX = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform vec3 to_right;  // of the screen
uniform vec3 to_up;
uniform float age;
uniform vec4 flight;  // gravity, life, growing, drag
in vec4 p3d_Vertex;   // a corner of the piece, seen from the front
in vec3 p3d_Normal;   // where it flies
in vec2 p3d_MultiTexCoord0;
out vec2 corner;
out float faded;

void main() {
    float time = flight.w > 0.0 ? (1.0 - exp(-flight.w * age)) / flight.w : age;
    vec3 center = p3d_Normal * time - vec3(0.0, 0.5 * flight.x * age * age, 0.0);
    center.y = max(center.y, 0.0);
    vec2 size = p3d_Vertex.xy * (1.0 + flight.z * age);
    corner = p3d_MultiTexCoord0;
    faded = 1.0 - smoothstep(0.35, 1.0, age / flight.y);
    gl_Position = p3d_ModelViewProjectionMatrix * vec4(center + to_right * size.x + to_up * size.y, 1.0);
}
"""
_BURST_FRAGMENT = """#version 150
uniform vec4 piece_color;
uniform float glows;  // 1 = sparks: they do not need any light
uniform float storm;
uniform vec3 sky_tint;
in vec2 corner;
in float faded;
out vec4 fragment_color;

void main() {
    float away = length(corner);
    float edge = piece_color.a < 0.6 ? 0.0 : 0.7;  // dust is soft, stones and drops are not
    float alpha = piece_color.a * faded * (1.0 - smoothstep(edge, 1.0, away));
    fragment_color = vec4(piece_color.rgb * mix(sky_tint * mix(1.0, 0.72, storm), vec3(1.0), glows), alpha);
}
"""

# Smoke of the fire in the cave, see smoke.py. The normal holds three numbers that are different for each cloud.
_SMOKE_VERTEX = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform float osg_FrameTime;
uniform vec3 to_right;  // of the screen
uniform vec3 to_up;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec2 p3d_MultiTexCoord0;
out vec2 corner;
out vec2 own;
out float thick;
out float lit;  // by the fire

void main() {
    vec3 n = p3d_Normal;
    float age = fract(osg_FrameTime * 0.065 + n.x);
    float up = 0.5 + 2.6 * (1.0 - exp(-4.0 * age));
    float away = 0.25 + 8.0 * pow(age, 1.15) * (0.45 + 0.75 * n.y);
    float turn = 6.283 * n.z + 0.9 * age;
    vec3 center = vec3(cos(turn) * away, up * (0.6 + 0.6 * n.y) * (1.0 - 0.35 * age), sin(turn) * away * 0.85);
    float size = 0.45 + 2.2 * sqrt(age);
    float roll = (n.y - 0.5) * osg_FrameTime * 0.25 + n.z * 6.283;
    corner = p3d_MultiTexCoord0;
    vec2 place = mat2(cos(roll), sin(roll), -sin(roll), cos(roll)) * p3d_Vertex.xy * size;
    own = n.yz * 40.0;
    thick = smoothstep(0.0, 0.10, age) * (1.0 - smoothstep(0.55, 1.0, age));
    lit = exp(-away / 3.2);
    gl_Position = p3d_ModelViewProjectionMatrix * vec4(center + to_right * place.x + to_up * place.y, 1.0);
}
"""
_SMOKE_FRAGMENT = """#version 150
uniform float strength;
uniform vec3 sky_tint;
in vec2 corner;
in vec2 own;
in float thick;
in float lit;
out vec4 fragment_color;

float random_at(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(random_at(i), random_at(i + vec2(1, 0)), f.x), mix(random_at(i + vec2(0, 1)), random_at(i + vec2(1, 1)), f.x), f.y);
}

void main() {
    float away = length(corner);
    if (away > 1.0) discard;
    float torn = 0.6 * noise(corner * 2.0 + own) + 0.4 * noise(corner * 5.5 + own);
    float alpha = smoothstep(1.0, 0.1, away) * smoothstep(0.22, 0.75, torn) * thick * strength * 0.46;
    vec3 color = vec3(0.60, 0.58, 0.56) * sky_tint + vec3(0.50, 0.25, 0.11) * lit;
    fragment_color = vec4(color, alpha);
}
"""

# Fireflies, see fireflies.py. A vertex is a corner of the light, its normal is where the firefly lives.
_FIREFLY_VERTEX = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform float osg_FrameTime;
uniform vec3 to_right;  // of the screen
uniform vec3 to_up;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec4 p3d_Color;  // three numbers that are different for each one
in vec2 p3d_MultiTexCoord0;
out vec2 corner;
out float shining;

void main() {
    vec3 own = p3d_Color.rgb;
    float t = osg_FrameTime * (0.25 + 0.2 * own.x) + own.y * 60.0;
    vec3 center = p3d_Normal + vec3(sin(t) + 0.5 * sin(2.3 * t + own.z * 6.0), 0.25 * sin(1.7 * t), cos(0.8 * t + own.x * 6.0)) * 0.7;
    shining = smoothstep(0.1, 0.8, sin(osg_FrameTime * (0.9 + 0.7 * own.z) + own.x * 6.283));
    corner = p3d_MultiTexCoord0;
    gl_Position = p3d_ModelViewProjectionMatrix * vec4(center + to_right * p3d_Vertex.x + to_up * p3d_Vertex.y, 1.0);
}
"""
_FIREFLY_FRAGMENT = """#version 150
uniform float strength;
in vec2 corner;
in float shining;
out vec4 fragment_color;

void main() {
    float away = length(corner);
    float middle = smoothstep(0.35, 0.15, away);
    float alpha = max(middle, 0.45 * pow(max(1.0 - away, 0.0), 2.0)) * shining * strength;
    fragment_color = vec4(mix(vec3(0.72, 0.95, 0.25), vec3(1.0, 1.0, 0.75), middle), alpha);
}
"""

# Butterflies and floating seeds, see butterflies.py. The normal is where it lives; alpha 0 = a seed.
_BUTTERFLY_VERTEX = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform float osg_FrameTime;
uniform vec3 to_right;  // of the screen
uniform vec3 to_up;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec4 p3d_Color;
in vec2 p3d_MultiTexCoord0;
out vec2 corner;
out vec4 paint;
out float shining;

vec3 way(float t, float own) {
    return vec3(sin(t + own * 60.0) + 0.5 * sin(2.7 * t + own * 21.0), 0.22 * sin(2.1 * t + own * 9.0), cos(0.8 * t + own * 37.0) + 0.5 * cos(1.9 * t));
}

void main() {
    float own = p3d_Vertex.z;
    bool is_seed = p3d_Color.a < 0.05;
    float t = osg_FrameTime * (is_seed ? 0.16 : 0.45 + 0.25 * own);
    vec3 center = p3d_Normal + way(t, own) * (is_seed ? 1.6 : 0.9);
    vec2 place = p3d_Vertex.xy;
    corner = p3d_MultiTexCoord0;
    paint = p3d_Color;
    shining = 1.0;
    if (is_seed) {
        shining = smoothstep(-0.2, 0.9, sin(osg_FrameTime * 0.7 + own * 50.0));
    } else {
        center.y += 0.05 * sin(osg_FrameTime * 9.0 + own * 80.0);
        place.x *= 0.22 + 0.78 * abs(sin(osg_FrameTime * (9.0 + 4.0 * own) + own * 30.0));  // the wings open and close
        vec3 moves = way(t + 0.05, own) - way(t, own);
        float lean = clamp(dot(moves, to_right) * 9.0, -0.8, 0.8);
        place = vec2(place.x * cos(lean) + place.y * sin(lean), place.y * cos(lean) - place.x * sin(lean));
    }
    gl_Position = p3d_ModelViewProjectionMatrix * vec4(center + to_right * place.x + to_up * place.y, 1.0);
}
"""
_BUTTERFLY_FRAGMENT = """#version 150
uniform float strength;
in vec2 corner;
in vec4 paint;
in float shining;
out vec4 fragment_color;

void main() {
    if (paint.a < 0.05) {
        fragment_color = vec4(paint.rgb, 0.75 * pow(max(1.0 - length(corner), 0.0), 1.5) * shining * strength);
        return;
    }
    vec2 p = vec2(abs(corner.x), corner.y);
    float upper = length((p - vec2(0.50, 0.36)) / vec2(0.50, 0.55)), lower = length((p - vec2(0.36, -0.42)) / vec2(0.36, 0.45));
    float wing = min(upper, lower), body = length((p - vec2(0.0, 0.0)) / vec2(0.09, 0.62));
    float inside = 1.0 - smoothstep(0.88, 1.0, min(wing, body));
    if (inside < 0.02) discard;
    float dark = max(smoothstep(0.74, 0.90, wing), 1.0 - smoothstep(0.85, 1.0, body));
    fragment_color = vec4(mix(paint.rgb, vec3(0.10, 0.07, 0.05), dark), inside * strength);
}
"""

# Bubbles and the small dust that floats in the sea, see bubbles.py. A vertex is a corner, its normal is where the bubble begins.
_BUBBLE_VERTEX = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform float osg_FrameTime;
uniform vec3 to_right;  // of the screen
uniform vec3 to_up;
uniform float rise;     // tiles that they go up
uniform float began;    // when somebody breathed out; below 0 = they rise all the time
uniform float is_dust;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec4 p3d_Color;  // three numbers that are different for each one
in vec2 p3d_MultiTexCoord0;
out vec2 corner;
out float seen;

void main() {
    vec3 own = p3d_Color.rgb;
    float seconds = is_dust > 0.5 ? 30.0 + 20.0 * own.x : rise / (0.9 + 0.7 * own.x);
    float life = began < 0.0 ? fract(osg_FrameTime / seconds + own.y) : (osg_FrameTime - began - own.y * 0.45) / seconds;
    float t = osg_FrameTime * (1.6 + own.z) + own.y * 40.0;
    float swing = is_dust > 0.5 ? 0.5 : 0.09;
    vec3 center = p3d_Normal + vec3(sin(t * (1.0 - 0.8 * is_dust)) * swing, life * rise * (is_dust > 0.5 ? -1.0 : 1.0), cos(t * (1.3 - is_dust)) * swing);
    seen = life <= 0.0 || life >= 1.0 ? 0.0 : smoothstep(0.0, 0.06, life) * smoothstep(1.0, 0.75, life);
    corner = p3d_MultiTexCoord0;
    float size = seen > 0.0 ? 0.7 + 0.6 * life : 0.0;
    gl_Position = p3d_ModelViewProjectionMatrix * vec4(center + (to_right * p3d_Vertex.x + to_up * p3d_Vertex.y) * size, 1.0);
}
"""
_BUBBLE_FRAGMENT = """#version 150
uniform float is_dust;
in vec2 corner;
in float seen;
out vec4 fragment_color;

void main() {
    float away = length(corner);
    if (is_dust > 0.5) {
        fragment_color = vec4(0.75, 0.95, 0.95, 0.30 * seen * smoothstep(1.0, 0.0, away));
        return;
    }
    float edge = smoothstep(0.55, 0.88, away) * smoothstep(1.0, 0.92, away);
    float shine = smoothstep(0.30, 0.10, length(corner - vec2(-0.35, 0.38)));
    float inside = 0.10 * smoothstep(1.0, 0.95, away);
    fragment_color = vec4(vec3(0.78, 0.95, 1.0), seen * (0.55 * edge + 0.9 * shine + inside));
}
"""
# The soft light around a pearl.
_GLOW_FRAGMENT = """#version 150
uniform float osg_FrameTime;
in vec2 place;
out vec4 fragment_color;

void main() {
    float away = length(vec2(place.x, place.y * 2.0 - 1.0));
    fragment_color = vec4(0.95, 0.90, 0.70, (0.30 + 0.04 * sin(osg_FrameTime * 0.8)) * pow(max(1.0 - away, 0.0), 2.0));
}
"""

# The eyes of the Minotaur in the dark.
_EMBER_FRAGMENT = """#version 150
uniform float strength;
in vec2 place;
out vec4 fragment_color;

void main() {
    float away = length(vec2(place.x, place.y * 2.0 - 1.0));
    float light = 0.45 * pow(max(1.0 - away, 0.0), 2.0) + smoothstep(0.30, 0.16, away);
    fragment_color = vec4(mix(vec3(1.0, 0.16, 0.02), vec3(1.0, 0.62, 0.25), smoothstep(0.25, 0.0, away)), light * strength);
}
"""

# The thread of Ariadne when somebody comes nearer in the dark, see thread_way.py.
_TREMBLING_VERTEX = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform float osg_FrameTime;
uniform float strength;
uniform float far;
in vec4 p3d_Vertex;
out vec2 place;

void main() {
    float part = p3d_Vertex.z / far, t = osg_FrameTime;
    float wave = sin(part * 38.0 - t * 34.0) * 0.6 + sin(part * 17.0 - t * 23.0) * 0.4;
    vec4 p = p3d_Vertex;
    p.x = p.x * 0.13 + wave * strength * 0.16 * sqrt(part) * (1.0 - part * 0.4);
    place = vec2(p3d_Vertex.x, part);
    gl_Position = p3d_ModelViewProjectionMatrix * p;
}
"""
_TREMBLING_FRAGMENT = """#version 150
uniform float osg_FrameTime;
uniform float strength;
in vec2 place;
out vec4 fragment_color;

void main() {
    float across = abs(place.x), line = smoothstep(0.26, 0.12, across) + 0.22 * pow(1.0 - across, 2.0);
    float pulse = 0.55 + 0.45 * sin(place.y * 9.0 - osg_FrameTime * (5.0 + 6.0 * strength));
    fragment_color = vec4(1.0, 0.80, 0.48, line * pulse * (1.0 - place.y) * (0.35 + 0.65 * strength));
}
"""

# What is seen through the hole in the roof, see night_sky.py. The brightest stars are those of the Bull.
_NIGHT_SKY_FRAGMENT = """#version 150
uniform float osg_FrameTime;
uniform float amount;
uniform float wide;
uniform sampler2D noise_map;
in vec2 uv;
out vec4 fragment_color;

float hash(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}

float clouds(vec2 p) { return texture(noise_map, p / 32.0).r; }

vec3 stars(vec2 p, float size, float share) {
    vec2 cell = floor(p * size);
    float own = hash(cell);
    if (own > share) return vec3(0.0);
    vec2 middle = vec2(hash(cell + 7.0), hash(cell + 19.0)) * 0.6 + 0.2;
    float bright = pow(hash(cell + 31.0), 3.0) * 0.9 + 0.12;
    float twinkle = 0.75 + 0.25 * sin(osg_FrameTime * (1.5 + 3.0 * hash(cell + 3.0)) + own * 90.0);
    float away = length(p * size - cell - middle);
    vec3 tint = mix(vec3(0.72, 0.82, 1.0), vec3(1.0, 0.86, 0.68), hash(cell + 43.0));
    return tint * bright * twinkle * (smoothstep(0.10, 0.0, away) + 0.10 * smoothstep(0.35, 0.0, away));
}

const vec3 BULL[13] = vec3[13](
    vec3(0.00, 0.00, 1.0), vec3(-0.035, 0.030, 0.45), vec3(-0.068, 0.050, 0.45), vec3(-0.050, 0.004, 0.40), vec3(-0.088, 0.018, 0.55),
    vec3(0.215, 0.165, 0.70), vec3(0.265, 0.050, 0.55), vec3(-0.215, -0.035, 0.45),
    vec3(-0.235, 0.190, 0.35), vec3(-0.250, 0.199, 0.38), vec3(-0.243, 0.210, 0.30), vec3(-0.262, 0.188, 0.28), vec3(-0.255, 0.212, 0.26)
);

void main() {
    vec2 p = (uv - 0.5) * vec2(wide, 1.0);
    float around = atan(p.y, p.x);
    vec2 edge_at = vec2(cos(around), sin(around));
    float edge = 0.435 + 0.16 * (clouds(edge_at * 2.2 + 5.0) - 0.5) + 0.07 * (clouds(edge_at * 9.0 + 11.0) - 0.5);
    float r = length(p / vec2(1.32, 1.0));
    vec2 sky = p + 3.0;

    vec3 color = mix(vec3(0.006, 0.010, 0.026), vec3(0.013, 0.021, 0.048), smoothstep(0.5, -0.5, p.y));
    float band = dot(p, normalize(vec2(-0.55, 1.0))) + 0.10;
    float dust = clouds(sky * 9.0) * 0.6 + clouds(sky * 23.0) * 0.4;
    float milky = exp(-band * band * 34.0) * smoothstep(0.25, 0.85, dust);
    color += milky * vec3(0.050, 0.053, 0.078);
    color += stars(sky, 26.0, 0.55) + 0.75 * stars(sky + 1.7, 55.0, 0.45 + 0.35 * milky) + 0.5 * stars(sky + 4.1, 105.0, 0.35 + 0.6 * milky);
    for (int i = 0; i < 13; i++) {
        float away = length(p - BULL[i].xy * 1.15 - vec2(0.03, -0.03)), light = BULL[i].z;
        vec3 tint = i == 0 ? vec3(1.0, 0.70, 0.42) : vec3(0.78, 0.87, 1.0);
        color += tint * light * (1.4 * smoothstep(0.0058, 0.0012, away) + 0.35 * exp(-away * away * 9000.0) + 0.08 * exp(-away * 60.0));
    }

    // The broken edge of the roof: black, only its thickness is touched by the light.
    float rock = smoothstep(edge - 0.004, edge + 0.004, r);
    float rough = clouds(p * 14.0 + 2.0) * 0.6 + clouds(p * 37.0) * 0.4;
    vec3 stone = vec3(0.040, 0.050, 0.075) * pow(rough, 2.0) * smoothstep(edge + 0.05, edge, r) + vec3(0.003);
    color = mix(color, stone, rock);
    color = max(color * 1.25 - 0.004, 0.0);
    fragment_color = vec4(pow(clamp(color, 0.0, 1.0), vec3(1.0 / 2.2)), amount);
}
"""
_PICTURE_VERTEX = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix;
in vec4 p3d_Vertex;
in vec2 p3d_MultiTexCoord0;
out vec2 uv;

void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    uv = p3d_MultiTexCoord0;
}
"""

# Bees, see swarm.py. The normal holds three numbers that are different for each one.
_BEE_VERTEX = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform float osg_FrameTime;
uniform vec3 to_right;  // of the screen
uniform vec3 to_up;
uniform vec3 trail;
uniform float strength;
uniform float spread;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec2 p3d_MultiTexCoord0;
out vec2 corner;
out float beat;

vec3 way(float t, vec3 own) {
    return vec3(
        sin(t + own.y * 40.0) + 0.6 * sin(2.3 * t + own.z * 17.0),
        0.7 * sin(1.3 * t + own.z * 31.0) + 0.3 * sin(3.1 * t + own.y * 9.0),
        cos(0.9 * t + own.x * 50.0) + 0.6 * cos(1.9 * t + own.y * 23.0)
    ) * (0.35 + 0.65 * own.z);
}

void main() {
    vec3 own = p3d_Normal;
    float t = osg_FrameTime * (2.6 + 2.0 * own.y);
    vec3 center = way(t, own) * spread + trail * own.y;
    vec3 moves = way(t + 0.05, own) - way(t, own) - trail * 0.1;
    float looks = dot(moves, to_right) < 0.0 ? -1.0 : 1.0;  // the head goes first
    float seen = step(own.x, strength - 0.001);
    corner = p3d_MultiTexCoord0;
    beat = own.z;
    gl_Position = p3d_ModelViewProjectionMatrix * vec4(center + (to_right * p3d_Vertex.x * looks + to_up * p3d_Vertex.y) * seen, 1.0);
}
"""
_BEE_FRAGMENT = """#version 150
in vec2 corner;
in float beat;
out vec4 fragment_color;

void main() {
    vec2 body = (corner - vec2(0.0, -0.15)) / vec2(0.72, 0.30);
    float inside = 1.0 - smoothstep(0.80, 1.0, length(body));
    float dark = max(smoothstep(0.30, 0.42, body.x), smoothstep(0.1, 0.5, sin(body.x * 11.0 + 1.5)));  // head and stripes
    vec3 color = mix(vec3(0.80, 0.47, 0.10), vec3(0.09, 0.055, 0.03), dark);
    vec2 wing = (corner - vec2(-0.12, 0.38)) / vec2(0.42, 0.42);
    float wings = (1.0 - smoothstep(0.6, 1.0, length(wing))) * (0.30 + 0.20 * beat);
    float alpha = max(inside, wings);
    if (alpha < 0.02) discard;
    fragment_color = vec4(mix(vec3(0.86, 0.88, 0.90), color, inside), alpha);
}
"""

# Rain covers the whole screen, in front of the world and behind the texts.
_RAIN_FRAGMENT = """#version 150
uniform float osg_FrameTime;
uniform float aspect_ratio;
uniform float storm;
uniform float lightning;
in vec2 place;
out vec4 fragment_color;

float hash(float n) { return fract(sin(n * 127.1) * 43758.5453); }

float drops(vec2 p, float columns, float speed, float seed) {
    p.x += p.y * 0.16;  // the wind
    float column = floor(p.x * columns);
    float chance = hash(column + seed);
    float fall = p.y * 1.3 + osg_FrameTime * speed * (0.8 + 0.4 * chance) + chance * 17.0;
    float drop = fract(fall);
    float is_there = step(0.45, hash(floor(fall) * 3.7 + column * 1.3 + seed));
    float across = abs(fract(p.x * columns) - 0.5);
    return is_there * smoothstep(0.0, 0.10, drop) * smoothstep(0.17, 0.10, drop) * smoothstep(0.16, 0.04, across);
}

void main() {
    vec2 p = vec2(place.x * aspect_ratio, place.y);
    float rain = drops(p, 95.0, 2.6, 1.0) * 0.30 + drops(p, 150.0, 2.0, 7.0) * 0.20 + drops(p, 52.0, 3.3, 3.0) * 0.26;
    float corners = smoothstep(0.35, 1.05, length((place - 0.5) * vec2(1.5, 1.35)));  // darker near the edges
    vec3 color = mix(vec3(0.02, 0.04, 0.07), vec3(0.78, 0.86, 0.95), clamp(rain * 4.0, 0.0, 1.0));
    float alpha = max(rain, corners * 0.55) * storm;
    fragment_color = vec4(mix(color, vec3(0.85, 0.92, 1.0), lightning * 0.6), alpha + lightning * 0.13);
}
"""


def _make(surface: str, inputs: str = "", change: str = "", in_shadow: str = "") -> Shader:
    """in_shadow: what is done first when the shadows are drawn."""
    return Shader.make(
        Shader.SL_GLSL,
        vertex=_VERTEX % {"inputs": inputs, "change": change},
        fragment=_FRAGMENT % {"surface": surface, "in_shadow": in_shadow},
    )


plain_shader = _make(_PLAIN)
stone_shader = _make(_STONE)
loose_stone_shader = _make(_LOOSE_STONE)
labyrinth_shader = _make(_LABYRINTH_WALL)
terrain_shader = _make(_TERRAIN)
water_shader = _make(_WATER, inputs=_SEA, change="position.y = sea_height(position.xz);")
wood_shader = _make(_WOOD)
seabed_shader = _make(_SEABED)
_WITH_PICTURE = _SWAY + " picture_place = p3d_MultiTexCoord0;"
_HOLES = "if (texture(plants, picture_place).a < 0.4) discard;"
jar_shader = _make("""
uniform sampler2D jars;
in vec2 picture_place;
Surface surface() {
    vec3 color = real_color(texture(jars, picture_place)) * vertex_color.rgb;
    float painted = smoothstep(0.10, 0.02, max(color.r, color.g));  // the black paint of the Greeks shines
    return Surface(color, world_normal, 0.10 + 0.30 * painted, 45.0, 1.0);
}
""", _SPRAY_INPUTS, "picture_place = p3d_MultiTexCoord0;")
spray_shader = _make(_SPRAY, _SPRAY_INPUTS, _WITH_PICTURE, _HOLES)
spray_crown_shader = _make(_SPRAY_CROWN, _SPRAY_INPUTS, _WITH_PICTURE, _HOLES)
blade_shader = _make(_BLADE, _GROW_INPUTS, _GROW + _SWAY)
leaf_shader = _make(_LEAF, change=_SWAY)
sea_leaf_shader = _make(_LEAF, change=_FLOW)
water_ring_shader = _make(_RING, _RING_INPUTS, _BEND_RING)
whirl_shader = _make(_WHIRL, _WHIRL_INPUTS, _BEND_WHIRL)
wet_ground_shader = _make(_WET)
dolphin_shader = _make(_PLAIN, _SWIM_INPUTS, _SWIM)
trunk_shader = _make(_TRUNK)
pillar_shader = _make(_PILLAR)
column_shader = _make(_COLUMN)
light_shaft_shader = Shader.make(Shader.SL_GLSL, vertex=_FIRE_VERTEX, fragment=_LIGHT_SHAFT_FRAGMENT)
sea_shaft_shader = Shader.make(
    Shader.SL_GLSL, vertex=_FIRE_VERTEX, fragment=_LIGHT_SHAFT_FRAGMENT.replace("vec4(1.0, 0.93, 0.70, 0.12", "vec4(0.32, 0.76, 0.90, 0.11"),
)
ember_shader = Shader.make(Shader.SL_GLSL, vertex=_FIRE_VERTEX, fragment=_EMBER_FRAGMENT)
trembling_shader = Shader.make(Shader.SL_GLSL, vertex=_TREMBLING_VERTEX, fragment=_TREMBLING_FRAGMENT)
night_sky_shader = Shader.make(Shader.SL_GLSL, vertex=_PICTURE_VERTEX, fragment=_NIGHT_SKY_FRAGMENT)
star_shaft_shader = Shader.make(
    Shader.SL_GLSL, vertex=_FIRE_VERTEX,
    fragment=_LIGHT_SHAFT_FRAGMENT.replace("vec4(1.0, 0.93, 0.70, 0.12", "vec4(0.55, 0.70, 1.0, strength * 0.13").replace("uniform float osg_FrameTime;", "uniform float osg_FrameTime;\nuniform float strength;"),
)
glow_shader = Shader.make(Shader.SL_GLSL, vertex=_FIRE_VERTEX, fragment=_GLOW_FRAGMENT)
bubble_shader = Shader.make(Shader.SL_GLSL, vertex=_BUBBLE_VERTEX, fragment=_BUBBLE_FRAGMENT)
fire_shader = Shader.make(Shader.SL_GLSL, vertex=_FIRE_VERTEX, fragment=_FIRE_FRAGMENT)
butterfly_shader = Shader.make(Shader.SL_GLSL, _BUTTERFLY_VERTEX, _BUTTERFLY_FRAGMENT)
firefly_shader = Shader.make(Shader.SL_GLSL, vertex=_FIREFLY_VERTEX, fragment=_FIREFLY_FRAGMENT)
bee_shader = Shader.make(Shader.SL_GLSL, vertex=_BEE_VERTEX, fragment=_BEE_FRAGMENT)
smoke_shader = Shader.make(Shader.SL_GLSL, vertex=_SMOKE_VERTEX, fragment=_SMOKE_FRAGMENT)
burst_shader = Shader.make(Shader.SL_GLSL, vertex=_BURST_VERTEX, fragment=_BURST_FRAGMENT)
rain_shader = Shader.make(Shader.SL_GLSL, vertex=_FIRE_VERTEX, fragment=_RAIN_FRAGMENT)

# Tufts of hair: flat pieces, from which everything between the hairs is cut out.
_HAIR_INPUTS = _FUR_INPUTS + """
out vec3 hair_color;
"""
_HAIR = """
uniform sampler2D p3d_Texture0;
uniform float flash;
in vec2 picture_place;
in vec3 hair_color;

Surface surface() {
    vec4 hair = texture(p3d_Texture0, picture_place);
    if (hair.a < 0.35) discard;
    vec3 color = shown_by_mouse(hair.rgb * hair_color * 1.15, flash);
    figure = 1.0;
    return Surface(color, world_normal, 0.05, 14.0, 1.0);
}
"""

# Bending characters by their bones on the graphics card instead of the processor
# saves about 5 ms per frame for every character on screen.
character_shader = ShaderAttrib.make(
    _make(_CHARACTER, _BONE_INPUTS, _BEND_BY_BONES)
).setFlag(ShaderAttrib.F_hardware_skinning, True)
fur_shader = ShaderAttrib.make(
    _make(_FUR, _FUR_INPUTS, "picture_place = p3d_MultiTexCoord0;" + _BEND_BY_BONES)
).setFlag(ShaderAttrib.F_hardware_skinning, True)
hair_shader = ShaderAttrib.make(
    _make(_HAIR, _HAIR_INPUTS, "picture_place = p3d_MultiTexCoord0; hair_color = p3d_Color.rgb;" + _FOLLOW_BONES)
).setFlag(ShaderAttrib.F_hardware_skinning, True)
