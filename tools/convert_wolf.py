"""Turn the downloaded wolf into the game's wolf model.

The model is "Gray Wolf (Northwestern Wolf) Rigged, Animated" by Animal Animator (https://animalanimator.com), license
CC BY 4.0. It was made smaller, has fewer bones and hair, and some of the movements are new.
https://sketchfab.com/3d-models/gray-wolf-northwestern-wolf-rigged-animated-747ff8f2e4ca4a4c8df2ae315db97c7b

Run from the project root (Blender 4.2). The last name is optional: a file that you can open in Blender yourself.
    blender -b --python tools/convert_wolf.py -- Wolfv6.glb assets/models/wolf.glb [wolf.blend]
"""
import sys
from pathlib import Path

import bpy

sys.path.append(str(Path(__file__).parent))
from export_model import export  # noqa: E402
from wolf_body import drop_small_bones, load, simplify, thin_out  # noqa: E402
from wolf_moves import FPS, make_moves  # noqa: E402

source, target, *blend = sys.argv[sys.argv.index("--") + 1:]

bpy.context.scene.render.fps = FPS
armature, parts = load(source)
drop_small_bones(armature, parts.values())
body = simplify(parts)
hair = thin_out(parts["Wolf_Fur"], body)
armature.data.pose_position = "POSE"
moves = make_moves(armature, body)

if blend:
    for move in moves:
        move.use_fake_user = True  # otherwise Blender forgets the ones that are not playing
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(blend[0]).resolve()))
export(armature, moves, target)
print("Triangles:", len(body.data.polygons), "and hair", 2 * len(hair.data.polygons), "bones:", len(armature.data.bones))
