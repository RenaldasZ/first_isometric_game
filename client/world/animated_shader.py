from panda3d.core import Shader, ShaderAttrib
from ursina.shaders import lit_with_shadows_shader

_BONES = """
uniform mat4 p3d_TransformTable[100];
in vec4 transform_weight;
in uvec4 transform_index;

void main() {
    mat4 bones = p3d_TransformTable[transform_index.x] * transform_weight.x
               + p3d_TransformTable[transform_index.y] * transform_weight.y
               + p3d_TransformTable[transform_index.z] * transform_weight.z
               + p3d_TransformTable[transform_index.w] * transform_weight.w;
    vec4 posed_vertex = bones * vertex;
    vec3 posed_normal = mat3(bones) * normal;
"""


def make_animated_shader() -> ShaderAttrib:
    """Ursina's light-and-shadow shader, extended to bend models by their bones.

    This moves the animation work from the processor to the graphics card. Without
    it, every character on screen costs about 5 ms per frame.
    """
    declarations, body = lit_with_shadows_shader.vertex.split("void main() {")
    body = body.replace("* vertex)", "* posed_vertex)").replace("* vertex;", "* posed_vertex;")
    body = body.replace("* normal)", "* posed_normal)")
    shader = Shader.make(
        Shader.SL_GLSL, vertex=declarations + _BONES + body,
        fragment=lit_with_shadows_shader.fragment,
    )
    return ShaderAttrib.make(shader).setFlag(ShaderAttrib.F_hardware_skinning, True)
