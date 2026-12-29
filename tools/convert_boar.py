"""Turn the downloaded wild boar into the game's boar model.

The model is "Bristled Wild Boar" by iRahulRajput (rt699448 on Sketchfab), license CC BY 4.0. It was made smaller,
and the tusks, bones and movements are new.
https://sketchfab.com/3d-models/bristled-wild-boar-3d-model-free-1c243598b9e54606a0bf1d8f5bf0a8b1

Run from the project root (Blender 4.2). The last name is optional: a file that you can open in Blender yourself.
    blender -b --python tools/convert_boar.py -- model.glb assets/models/boar.glb [boar.blend]
The leader of the herd is made from the same model:
    blender -b --python tools/convert_boar.py -- model.glb assets/models/boar_leader.glb [boar.blend] --leader
"""
import sys
from pathlib import Path

import bpy

sys.path.append(str(Path(__file__).parent))
from animal_bones import add_bones  # noqa: E402
from animal_moves import FPS  # noqa: E402
from boar_body import BONES, THICK, add_tusks, load, simplify  # noqa: E402
from boar_leader import add_collar, add_mane, grow, hang_on_skin, paint  # noqa: E402
from boar_moves import make_moves  # noqa: E402
from export_model import export  # noqa: E402

words = sys.argv[sys.argv.index("--") + 1:]
is_leader = "--leader" in words
source, target, *blend = (word for word in words if word != "--leader")

bpy.context.scene.render.fps = FPS
body = simplify(load(source))
if is_leader:
    grow(body)
    paint(body)
    collar, *plates = add_collar(body)
    add_mane(body)
    worn = [add_tusks(left=1.75, right=1.6, broken_at=0.6), collar, *plates]
else:
    worn = [add_tusks()]
armature = add_bones(body, BONES, THICK, *worn)
if is_leader:
    hang_on_skin(collar, body, *plates)
moves = make_moves(armature, body, is_leader)

if blend:
    for move in moves:
        move.use_fake_user = True  # otherwise Blender forgets the ones that are not playing
    armature.animation_data.action = next(move for move in moves if move.name == "run")
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 14
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(blend[0]).resolve()))
export(armature, moves, target)
print("Triangles:", len(body.data.polygons) + 2 * sum(len(item.data.polygons) for item in worn))
