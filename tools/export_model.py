"""Saves a finished model with all its movements for the game."""
import bpy

GAME_FPS = 30  # Panda3D reads movements at this speed. At another one it would repeat some of the frames.


def export(armature, actions, target: str) -> None:
    scene = bpy.context.scene
    slower = GAME_FPS / scene.render.fps  # more frames for the same time
    for action in actions:
        track = armature.animation_data.nla_tracks.new()
        track.name = action.name
        track.strips.new(action.name, 1, action).scale = slower
    armature.animation_data.action = None
    scene.render.fps = GAME_FPS
    bpy.ops.export_scene.gltf(
        filepath=target, export_format="GLB", export_animation_mode="NLA_TRACKS",
        export_anim_slide_to_zero=True,  # otherwise every movement starts with a frame that stands still
        export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_yup=True,
    )
