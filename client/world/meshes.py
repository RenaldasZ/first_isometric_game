"""Helps to build one big shape out of many small ones: that is much faster to draw."""
from ursina import Mesh, Vec3


class MeshBuilder:
    def __init__(self) -> None:
        self.vertices: list[Vec3] = []
        self.normals: list[Vec3] = []
        self.colors: list = []
        self.triangles: list[int] = []
        self.uvs: list[tuple[float, float]] = []  # only for shapes with a picture

    def add(self, vertices, normals, colors, triangles, uvs=()) -> None:
        """Add a shape. Its triangles count its own vertices from 0."""
        first = len(self.vertices)
        self.vertices += vertices
        self.normals += normals
        self.colors += colors
        self.triangles += [first + i for i in triangles]
        self.uvs += uvs

    def build(self) -> Mesh:
        return Mesh(
            vertices=self.vertices, normals=self.normals, colors=self.colors,
            triangles=self.triangles, uvs=self.uvs or None,
        )


def smooth_normals(vertices: list[Vec3], triangles: list[int]) -> list[Vec3]:
    """Which way the surface of a round closed shape faces at every vertex."""
    totals = [Vec3(0, 0, 0) for _ in vertices]
    center = sum(vertices, Vec3(0, 0, 0)) / len(vertices)
    for i in range(0, len(triangles), 3):
        a, b, c = triangles[i:i + 3]
        normal = (vertices[b] - vertices[a]).cross(vertices[c] - vertices[a])
        if normal.dot(vertices[a] - center) < 0:
            normal = -normal
        for index in (a, b, c):
            totals[index] += normal
    return [n.normalized() if n.length() else Vec3(0, 1, 0) for n in totals]


def surface_mesh(xs: list[float], zs: list[float], point, is_hidden=lambda corners: False) -> Mesh:
    """Build a sheet of triangles; point(x, z) returns the height, normal and color there.

    is_hidden(colors of four corners) says which squares to leave out.
    """
    vertices, normals, colors, triangles = [], [], [], []
    for z in zs:
        for x in xs:
            height, normal, tint = point(x, z)
            vertices.append(Vec3(x, height, z))
            normals.append(normal)
            colors.append(tint)
    row = len(xs)
    for i in range(len(zs) - 1):
        for j in range(row - 1):
            a = i * row + j
            if is_hidden([colors[a], colors[a + 1], colors[a + row], colors[a + row + 1]]):
                continue
            triangles += [a, a + row, a + 1, a + 1, a + row, a + row + 1]
    return Mesh(vertices=vertices, triangles=triangles, normals=normals, colors=colors)
