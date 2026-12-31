import json
import struct
import unittest
from dataclasses import fields
from pathlib import Path

from client.world.looks import MODELS, WEAPON_LOOKS, look_of

NAMES = ("attack", "second_attack", "next_attack", "armed_idle", "armed_run", "lift", "blow", "gather", "wax")


def movements_in(model: Path) -> set[str]:
    """Names of the animations in a .glb file: after 12 bytes comes its description, as JSON."""
    data = model.read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    return {animation["name"] for animation in json.loads(data[20:20 + length])["animations"]}


class MovementTest(unittest.TestCase):
    def test_both_players_know_every_movement_of_every_weapon(self) -> None:
        self.assertLessEqual(set(NAMES), {field.name for field in fields(look_of("player", None))})
        for gender, (model, _) in MODELS.items():
            known = movements_in(Path(model))
            for weapon in WEAPON_LOOKS:
                look = look_of("player", None, weapon)
                wanted = {getattr(look, name) for name in NAMES} | {skill.animation for skill in look.skills}
                self.assertLessEqual(wanted - {None}, known, (gender, weapon))


if __name__ == "__main__":
    unittest.main()
