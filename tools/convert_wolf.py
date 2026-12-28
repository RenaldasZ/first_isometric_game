"""Turn the downloaded wolf into the game's wolf model.

The model is "Gray Wolf (Northwestern Wolf) Rigged, Animated" by Animal Animator (https://animalanimator.com), license
CC BY 4.0. It was made smaller, has fewer bones and hair, and some of the movements are new.
https://sketchfab.com/3d-models/gray-wolf-northwestern-wolf-rigged-animated-747ff8f2e4ca4a4c8df2ae315db97c7b

Run from the project root (Blender 4.2). The last name is optional: a file that you can open in Blender yourself.
    blender -b --python tools/convert_wolf.py -- Wolfv6.glb assets/models/wolf.glb [wolf.blend]
Lycaon, the leader of the pack, is made from the same model:
    blender -b --python tools/convert_wolf.py -- Wolfv6.glb assets/models/lycaon.glb [lycaon.blend] --leader
"""
import sys
from pathlib import Path

import bpy

sys.path.append(str(Path(__file__).parent))
from export_model import export  # noqa: E402
from wolf_body import ONE_TUFT_OF, drop_small_bones, load, simplify, thin_out  # noqa: E402
from wolf_leader import age, grow, one_tuft_of  # noqa: E402
from wolf_moves import FPS, make_moves  # noqa: E402

words = sys.argv[sys.argv.index("--") + 1:]
is_leader = "--leader" in words
source, target, *blend = (word for word in words if word != "--leader")

bpy.context.scene.render.fps = FPS
armature, parts = load(source)
drop_small_bones(armature, parts.values())
body = simplify(parts)
hair = thin_out(parts["Wolf_Fur"], body, one_tuft_of if is_leader else lambda root: ONE_TUFT_OF)
if is_leader:
    grow(body, hair)
    age(body, hair)
armature.data.pose_position = "POSE"
moves = make_moves(armature, body, is_leader)

if blend:
    for move in moves:
        move.use_fake_user = True  # otherwise Blender forgets the ones that are not playing
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(blend[0]).resolve()))
export(armature, moves, target)
print("Triangles:", len(body.data.polygons), "and hair", 2 * len(hair.data.polygons), "bones:", len(armature.data.bones))
