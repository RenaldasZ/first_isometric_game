"""Dark panels with a golden edge, buttons that look the same, and bars that show how much of something is left.

The graphics card draws the edges (see the shaders at the end), so they are sharp in a window of any size.
"""
from panda3d.core import Shader, Vec2, Vec4
from ursina import Button, Entity, Vec3, color

from client.config import GOLD_COLOR

DARK = color.rgba(0.060, 0.045, 0.035, 0.80)
GOLD = color.hex(GOLD_COLOR)
QUIET_GOLD = color.rgba(0.70, 0.52, 0.24, 0.75)
BRONZE = color.rgba(0.46, 0.36, 0.23, 0.9)
LINE, ROUND = 0.0022, 0.010  # how thick the edge is, and how round the corners are; the height of the window is 1

Size = tuple[float, float]


class Frame(Entity):
    def __init__(
        self, parent: Entity, size: Size, position: Vec3 = Vec3(0, 0, 0), origin: tuple[float, float] = (0, 0), fill=DARK, line_color=QUIET_GOLD,
        line: float = LINE, roundness: float = ROUND, band: float = 0.0, **more,
    ) -> None:
        """band: the height of a Greek pattern along the upper edge."""
        super().__init__(parent=parent, model="quad", origin=origin, position=position, color=fill, **more)
        self.model.setShader(frame_shader)
        self.model.setShaderInput("band", band)
        self.set_line(line_color, line)
        self.resize(size, roundness)

    def resize(self, size: Size, roundness: float = ROUND) -> None:
        self.scale = size
        self.model.setShaderInput("size", Vec2(*size))
        self.model.setShaderInput("roundness", min(roundness, min(size) / 2))

    def set_line(self, line_color, line: float = LINE) -> None:
        self.model.setShaderInput("line_color", Vec4(*line_color))
        self.model.setShaderInput("line", line)


def dress(button: Button, size: Size, line_color=BRONZE, line: float = LINE, roundness: float = ROUND) -> Button:
    """Give a button the same edge. It has to be made with model="quad"."""
    for name, value in (("size", Vec2(*size)), ("line_color", Vec4(*line_color)), ("line", line), ("roundness", roundness), ("band", 0.0)):
        button.model.setShaderInput(name, value)
    button.model.setShader(frame_shader)
    return button


class Bar(Entity):
    """From the left to the right. What was lost a moment ago stays pale for a while."""

    def __init__(self, parent: Entity, size: Size, full_color, position: Vec3 = Vec3(0, 0, 0), notches: int = 0) -> None:
        """notches: into how many parts thin lines divide it."""
        super().__init__(parent=parent, model="quad", position=position, scale=size)
        self.model.setShader(bar_shader)
        for name, value in (("size", Vec2(*size)), ("full_color", Vec4(*full_color)), ("notches", float(notches))):
            self.model.setShaderInput(name, value)
        self.show_share(0.0)

    def show_share(self, share: float, before: float = 0.0) -> None:
        """Both are from 0 to 1. before: how much there was a moment ago."""
        self.model.setShaderInput("share", Vec2(share, max(before, share)))


_VERTEX = """#version 150
uniform mat4 p3d_ModelViewProjectionMatrix;
in vec4 p3d_Vertex;
in vec2 p3d_MultiTexCoord0;
out vec2 at;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    at = p3d_MultiTexCoord0;
}
"""

_SHAPE = """#version 150
uniform vec2 size;
in vec2 at;
out vec4 fragment_color;

// Below 0 inside a rectangle with round corners: how far its edge is.
float to_edge(vec2 p, vec2 whole, float corner) {
    vec2 q = abs(p) - whole * 0.5 + corner;
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - corner;
}
"""

_FRAME = _SHAPE + """
uniform vec4 p3d_ColorScale;
uniform vec4 line_color;
uniform float line;
uniform float roundness;
uniform float band;

const int KEY[5] = int[5](63, 1, 29, 17, 31);  // a meander: rows from below, six bits in each

void main() {
    vec2 p = (at - 0.5) * size;
    float edge = to_edge(p, size, roundness), pixel = max(fwidth(p.y), 0.00001);
    float inside = clamp(0.5 - edge / pixel, 0.0, 1.0);
    vec4 color = p3d_ColorScale;
    color.rgb *= mix(0.78, 1.22, at.y);  // light comes from above
    color.rgb += 0.05 * color.rgb * smoothstep(-0.03, 0.0, edge);
    if (band > 0.0) {
        float down = size.y * 0.5 - p.y - 0.008, piece = band / 5.0;
        vec2 cell = vec2((p.x + size.x * 0.5) / piece, 5.0 - down / piece);
        float row = floor(cell.y);
        if (row >= 0.0 && row < 5.0 && abs(p.x) < size.x * 0.5 - 0.012) {
            int bit = (KEY[int(row)] >> int(mod(cell.x, 6.0))) & 1;
            color = mix(color, vec4(line_color.rgb, 1.0), 0.55 * float(bit));
        }
    }
    float width = max(line, pixel * 1.1);
    float gold = clamp(0.5 + (edge + width) / pixel, 0.0, 1.0);
    float thin = clamp(1.0 - abs(edge + width * 3.2) / pixel, 0.0, 1.0) * 0.30 * step(line, 0.004);
    vec4 rim = vec4(line_color.rgb * mix(0.75, 1.25, at.y), line_color.a);
    color.rgb = mix(color.rgb, rim.rgb, max(gold, thin) * rim.a);
    color.a = max(color.a, gold * rim.a);
    fragment_color = vec4(color.rgb, color.a * inside);
}
"""

_BAR = _SHAPE + """
uniform vec4 full_color;
uniform vec2 share;
uniform float notches;

void main() {
    vec2 p = (at - 0.5) * size;
    float edge = to_edge(p, size, min(size.y * 0.5, 0.008)), pixel = max(fwidth(p.y), 0.00001);
    float inside = clamp(0.5 - edge / pixel, 0.0, 1.0);
    vec3 empty = vec3(0.045, 0.035, 0.030) * mix(1.6, 0.7, at.y);
    // As if it were a glass pipe: bright near the top, dark at the bottom.
    vec3 full = full_color.rgb * (0.55 + 0.55 * at.y) + vec3(0.30) * smoothstep(0.30, 0.0, abs(at.y - 0.76)) * full_color.rgb;
    float x = at.x * size.x, there = clamp((share.x * size.x - x) / pixel, 0.0, 1.0);
    float lost = clamp((share.y * size.x - x) / pixel, 0.0, 1.0);
    vec3 color = mix(mix(empty, vec3(0.90, 0.80, 0.60), lost), full, there);
    color += full_color.rgb * 0.5 * there * smoothstep(0.012, 0.0, share.x * size.x - x) * step(share.x, 0.995);
    if (notches > 0.0) {
        float away = abs(fract(at.x * notches + 0.5) - 0.5) / notches * size.x;
        color *= 1.0 - 0.35 * step(away, pixel * 0.7) * step(0.01, at.x) * step(at.x, 0.99);
    }
    color *= 1.0 - 0.45 * smoothstep(-0.004, 0.0, edge);
    fragment_color = vec4(color, inside);
}
"""

frame_shader = Shader.make(Shader.SL_GLSL, _VERTEX, _FRAME)
bar_shader = Shader.make(Shader.SL_GLSL, _VERTEX, _BAR)
