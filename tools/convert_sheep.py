"""Turn the downloaded sheep into the game's sheep model, one of the flock of Polyphemus.

The model is "Sheep" by kenchoo, license CC BY 4.0. It was made from "Nz Inbred Sheep" by MightyGangsta13, license CC BY 4.0.
It was made smoother and as big as an ox, and the bones and movements are new.
https://sketchfab.com/3d-models/sheep-08b05ae799d947f1a68c49b2d661eb53

Run from the project root (Blender 4.2 or 5.3). The last name is optional: a file that you can open in Blender yourself.
    blender -b --python tools/convert_sheep.py -- sheep.glb assets/models/sheep.glb [sheep.blend]
"""
import sys
from pathlib import Path

import bpy

sys.path.append(str(Path(__file__).parent))
from animal_bones import add_bones  # noqa: E402
from animal_moves import FPS  # noqa: E402
from export_model import export  # noqa: E402
from sheep_body import BONES, THICK, load, make_smoother  # noqa: E402
from sheep_moves import make_moves  # noqa: E402

source, target, *blend = sys.argv[sys.argv.index("--") + 1:]

bpy.context.scene.render.fps = FPS
body = make_smoother(load(source))
armature = add_bones(body, BONES, THICK)
moves = make_moves(armature)

if blend:
    for move in moves:
        move.use_fake_user = True  # otherwise Blender forgets the ones that are not playing
    armature.animation_data.action = moves[0]
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(blend[0]).resolve()))
export(armature, moves, target)
print("Triangles:", sum(len(polygon.vertices) - 2 for polygon in body.data.polygons))
