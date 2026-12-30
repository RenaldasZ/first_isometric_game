"""What the window shows while the game is being made, before its first real frame."""
import builtins

from ursina import Entity, Text, camera, color

from client.world.cleanup import destroy_all


class Loading(Entity):
    def __init__(self) -> None:
        super().__init__(parent=camera.ui, z=-5)
        Entity(parent=self, model="quad", color=color.black, scale=10)
        Text("Žaidimas kraunamas...", parent=self, origin=(0, 0), z=-1, scale=1.8)
        builtins.base.camNode.setActive(False)  # only half of the world is there: do not draw it yet
        self.show_frame()

    @staticmethod
    def show_frame() -> None:
        """Call it between two pieces of long work: otherwise Windows says that the game does not respond."""
        builtins.base.graphicsEngine.renderFrame()

    def finish(self) -> None:
        builtins.base.camNode.setActive(True)
        destroy_all(self)
