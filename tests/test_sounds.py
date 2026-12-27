import unittest

from client.config import SOUNDS
from client.world.sounds import INFOS, LOOPS, SoundBox


class SoundsTest(unittest.TestCase):
    def test_every_sound_has_its_files(self) -> None:
        for name, info in INFOS.items():
            files = [name] if info.versions == 1 else [f"{name}_{i + 1}" for i in range(info.versions)]
            for file in files:
                self.assertTrue((SOUNDS / f"{file}.ogg").is_file(), file)
        for name in LOOPS:
            self.assertTrue((SOUNDS / f"{name}.ogg").is_file(), name)

    def test_silent_until_loaded(self) -> None:
        box = SoundBox()
        box.play("roar")
        box.keep_playing("waves", 1.0)
        box.switch()
        box.stop()


if __name__ == "__main__":
    unittest.main()
