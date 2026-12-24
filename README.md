# first_isometric_game

A 3D isometric multiplayer game prototype. Players share a 40x40 map and see each other move in real time.
The client is written with Ursina, the server with Litestar, and they talk over WebSockets.

## Run

From the project root, with Python 3.12:

```
pip install -r requirements.txt
python -m server.main
python -m client.main
```

Start the client in several terminals to see several players. To join a server on another computer:

```
python -m client.main --server ws://192.168.1.10:8000/
```

Server settings can be overridden with the environment variables `GAME_HOST`, `GAME_PORT` and `GAME_DEBUG`.

## Controls

- **WASD / arrow keys**: move in 8 directions
- **Left mouse button**: walk to a tile (hold to follow the cursor)
- **Mouse wheel**: zoom

## Tests

```
python -m unittest
```

## Structure

```
shared/
└── world.py            # map size, directions and movement rules used by both sides

server/
├── main.py             # entrypoint
├── app.py              # WebSocket route
├── game.py             # authoritative state: join, leave, move, broadcast
├── messages.py         # message formats
└── config.py           # settings from environment variables

client/
├── main.py                 # entrypoint
├── config.py               # window, zoom, colors, player speed
├── core/                   # game rules on the client, no graphics
│   ├── network.py          # WebSocket connection on a background thread
│   ├── state.py            # local copy of the world, move prediction
│   ├── player.py           # a player and its smooth movement
│   ├── input.py            # turns keys and clicks into steps
│   └── pathfinding.py      # A* search
├── world/                  # things you see on the map
│   ├── hero.py             # animated 3D character
│   ├── island.py           # ground, sea, grass, rocks and ruins
│   ├── tree.py             # olive tree in the middle of the map
│   ├── light.py            # sun and shadows
│   ├── noise_map.py        # random pattern for sand, grass and water
│   ├── shaders.py          # how surfaces look, runs on the graphics card
│   └── shapes.py           # simple shapes, map -> 3D coordinates
├── scenes/
│   └── game_scene.py       # connects everything, camera
└── ui/
    └── hud.py              # status text

assets/models/hero.glb      # character model, made by tools/convert_hero.py
tools/convert_hero.py       # Blender script: Mixamo FBX -> game model
tests/
```

The server decides where everyone is. The client moves its own player immediately and corrects itself
if the server's reply disagrees.
