"""Clay jars, modelled and painted by tools/make_jars.py."""
from dataclasses import dataclass
from functools import cache
from math import cos, sin
from typing import Literal

from panda3d.core import CS_yup_left, Filename, GeomVertexReader, LMatrix4f, NodePath, getDefaultCoordinateSystem
from ursina import Entity, Vec3, color

from client.config import ASSETS
from client.world.meshes import MeshBuilder
from client.world.shaders import jar_shader

JarKind = Literal["amphora", "water", "store"]  # for wine and oil; for water; the big ones of the Cretans


@dataclass(frozen=True)
class _Shape:
    vertices: list[Vec3]
    normals: list[Vec3]
    uvs: list[tuple[float, float]]
    triangles: list[int]


@cache
def _shape_of(kind: JarKind) -> _Shape:
    from gltf import load_model  # it is slow to import, and tests without jars do not need it

    path = Filename.fromOsSpecific(str(ASSETS / "models" / f"jar_{kind}.glb"))
    turned = LMatrix4f.convertMat(getDefaultCoordinateSystem(), CS_yup_left)  # tests have no window, and there z is up
    vertices, normals, uvs, triangles = [], [], [], []
    for part in NodePath(load_model(path)).findAllMatches("**/+GeomNode"):
        for geom in part.node().getGeoms():
            first, data = len(vertices), geom.getVertexData()
            place, normal, uv = (GeomVertexReader(data, name) for name in ("vertex", "normal", "texcoord.0"))
            while not place.isAtEnd():
                vertices.append(Vec3(*turned.xformPoint(place.getData3())))
                normals.append(Vec3(*turned.xformVec(normal.getData3())))
                uvs.append(tuple(uv.getData2()))
            for piece in geom.getPrimitives():
                piece = piece.decompose()
                triangles += [first + piece.getVertex(i) for i in range(piece.getNumVertices())]
    return _Shape(vertices, normals, uvs, triangles)


def add_jar(mesh: MeshBuilder, position: Vec3, size: float, kind: JarKind = "amphora", turn: float = 0.5) -> None:
    """About 65 cm high when size is 1. The mesh can have nothing else but jars. turn: in radians, where its handles are."""
    shape, c, s = _shape_of(kind), cos(turn), sin(turn)

    def turned(v: Vec3) -> Vec3:
        return Vec3(v.x * c + v.z * s, v.y, v.z * c - v.x * s)

    shade = 0.94 + 0.12 * abs(sin(position.x * 7.1 + position.z * 3.7))  # not all of them come from one oven
    mesh.add(
        [position + turned(v) * size for v in shape.vertices], [turned(n) for n in shape.normals],
        [color.rgba(shade, shade, shade, 1)] * len(shape.vertices), shape.triangles, shape.uvs,
    )


def show_jars(parent: Entity, mesh: MeshBuilder) -> Entity:
    return Entity(parent=parent, model=mesh.build(), shader=jar_shader, double_sided=True)
