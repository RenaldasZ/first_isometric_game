"""Turn the downloaded wild boar into the game's boar model.

The model is "Bristled Wild Boar" by iRahulRajput (rt699448 on Sketchfab), license CC BY 4.0. It was made smaller,
and the tusks, bones and movements are new.
https://sketchfab.com/3d-models/bristled-wild-boar-3d-model-free-1c243598b9e54606a0bf1d8f5bf0a8b1

Run from the project root (Blender 4.2). The last name is optional: a file that you can open in Blender yourself.
    blender -b --python tools/convert_boar.py -- model.glb assets/models/boar.glb [boar.blend]
"""
import sys
from pathlib import Path

import bpy

sys.path.append(str(Path(__file__).parent))
from boar_body import add_bones, add_tusks, load, simplify  # noqa: E402
from boar_moves import FPS, make_moves  # noqa: E402
from export_model import export  # noqa: E402

source, target, *blend = sys.argv[sys.argv.index("--") + 1:]

bpy.context.scene.render.fps = FPS
body = simplify(load(source))
tusks = add_tusks(body)
armature = add_bones(body, tusks)
moves = make_moves(armature, body)

if blend:
    for move in moves:
        move.use_fake_user = True  # otherwise Blender forgets the ones that are not playing
    armature.animation_data.action = next(move for move in moves if move.name == "run")
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 14
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(blend[0]).resolve()))
export(armature, moves, target)
print("Triangles:", len(body.data.polygons) + 2 * len(tusks.data.polygons))
