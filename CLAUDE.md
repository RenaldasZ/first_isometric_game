# Isometric RPG of ancient legends

Python only: Ursina client, Litestar server. The story is in `docs/istorija.md`, the plan in `docs/planas.md`,
and what every file does in `README.md`. Read the plan before starting something new.

## Commands
- Server: `venv/Scripts/python.exe -m server.main`; game: `venv/Scripts/python.exe -m client.main`
- Before a commit: `venv/Scripts/python.exe tools/check.py`; after it: the same with `--clean`

## How we work
- The author knows only Python and speaks Lithuanian. Explain in plain Lithuanian, one small step at a time.
- Code, comments and commit messages are in simple English. Texts of the game are Lithuanian.
- Prove a change by playing the game and looking at pictures, not only with tests.
- After a fix, repeat exactly what had failed.
- Before a fix, find the real cause.

## Never without asking
- Push to GitHub, or commit without a yes.
- Download a file: first say its name, source, size and license.
- Change the movements of the heroine that already exist.
- Touch `data/`: it holds the characters and passwords of real players. Tests use their own database.

## Taste
- Realistic faces, bodies, movements and grips of weapons. Women are not too muscular.
- Soft sounds that swell slowly. Voices and animals from real recordings, not synthetic ones.
- Texts of tasks do not give away what will happen.
