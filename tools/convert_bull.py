"""Turn the downloaded bull into the game's bull, the one that people of Crete leap over.

The model is "bull walk cycle" by Lucy Greenhill (Leafalu, also C44t, on Sketchfab), license CC BY 4.0.
It was made smaller and stands on straight legs; the horns, eyes, colors, bones and movements are new.
https://sketchfab.com/3d-models/bull-walk-cycle-d59e56bc90a34bcd826d02798a54ac96

Run from the project root (Blender 4.2). The last name is optional: a file that you can open in Blender yourself.
    blender -b --python tools/convert_bull.py -- bull_walk_cycle.glb assets/models/bull.glb [bull.blend]
"""
import sys
from pathlib import Path

import bpy

sys.path.append(str(Path(__file__).parent))
from animal_bones import add_bones  # noqa: E402
from animal_moves import FPS  # noqa: E402
from bull_body import BONES, THICK, hold_together, load  # noqa: E402
from bull_moves import make_moves  # noqa: E402
from bull_paint import paint  # noqa: E402
from export_model import export  # noqa: E402

source, target, *blend = sys.argv[sys.argv.index("--") + 1:]

bpy.context.scene.render.fps = FPS
body = load(source)
paint(body)
armature = add_bones(body, BONES, THICK)
hold_together(body)
moves = make_moves(armature)

if blend:
    for move in moves:
        move.use_fake_user = True  # otherwise Blender forgets the ones that are not playing
    armature.animation_data.action = moves[0]
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(blend[0]).resolve()))
export(armature, moves, target)
print("Triangles:", sum(len(polygon.vertices) - 2 for polygon in body.data.polygons))
