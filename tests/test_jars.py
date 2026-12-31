import unittest

from ursina import Vec3

from client.world.jars import add_jar
from client.world.meshes import MeshBuilder


class JarTest(unittest.TestCase):
    def test_every_jar_stands_on_its_foot(self) -> None:
        for kind in ("amphora", "water", "store"):
            mesh = MeshBuilder()
            add_jar(mesh, Vec3(3, 1, -2), 1.0, kind)
            heights = [v.y for v in mesh.vertices]
            self.assertAlmostEqual(min(heights), 1.0, delta=0.02)
            self.assertTrue(1.5 < max(heights) < 1.7, kind)
            self.assertEqual(len(mesh.uvs), len(mesh.vertices))


if __name__ == "__main__":
    unittest.main()
