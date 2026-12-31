# first_isometric_game

A 3D isometric multiplayer game prototype. Players share a 40x40 map, see each other in real time
and fight the cyclopes who come from the sea. Everyone first makes a character: looks, a keepsake and a name.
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

While changing the code, start the client with `python -m client.dev` instead. It opens the window again
every time you save a file in `client/` or `shared/`. If the code has an error, fix it and save again.
The server restarts by itself too.

Server settings can be overridden with the environment variables `GAME_HOST`, `GAME_PORT`, `GAME_DEBUG`,
`GAME_DATABASE`, `GAME_CERTIFICATE` and `GAME_CERTIFICATE_KEY`.

## Characters

Everyone can have up to 3 characters. The server saves them in `data/game.db`, which is not in git.
They belong to an account with a name and a password, which you make the first time you start the client.
Then the client keeps a secret key in `.isometric_game/player.json` in your home folder, so it does not ask
for the password again until you sign out. Characters made before there were accounts move to the first
account made on the same computer.

To be another person on the same computer, use another file: `python -m client.main --key other.json`.

The server saves neither passwords nor keys, only their hashes. If someone forgets a password, the owner of
the server can set a new one: `python -m server.set_password NAME`. Whoever remembers it can change it
in the window with the list of characters.

At home the connection is open (`ws://`). Over the internet passwords could be read on the way, so the client
refuses such an address unless it starts with `wss://`. For that the server needs a certificate for its domain name:
give the files in `GAME_CERTIFICATE` and `GAME_CERTIFICATE_KEY`.

## Controls

- **WASD / arrow keys**: move in 8 directions
- **Left mouse button**: walk to a tile (hold to follow the cursor), or click an enemy to attack it,
  or click Aithra to talk, a ripe vegetable to pick it, the pitchfork to take it, loose hay to rake it,
  or the seashell by the sea to call another cyclops when you have beaten the first one
- **E**: talk to Aithra, pick a vegetable, take the pitchfork, rake hay, blow into the seashell
  or try to lift the heavy stone when you are near. After the first chapter, also sail by boat to the forest and back
- **F**: eat the bread and cheese from Aithra, which heals you once; she gives more
- **Space** (hold): attack the nearest enemy in reach. Run out of the red circle before the cyclops strikes the ground!
- **Space** in the yard of the bull: leap over it when it is near.
- **Q, R**: the two strong blows of your weapon. Heracles teaches them in the forest
- **T**: the wave that throws enemies back. Poseidon gives it at the bottom of the sea
- **Enter**: write to everyone, on the island and in the forest; Enter again sends it, Esc closes the line
- **Mouse wheel**: zoom
- **M**: turn the sounds off or on
- **Alt+Enter or F11**: full screen, and back to the window

## Tests

```
python -m unittest
```

## Structure

```
shared/
├── world.py            # map size, directions and movement rules used by both sides
├── places.py           # all places: where players begin, the boat, doors, blocked tiles
├── forest.py           # map of the forest: trees, paths, the stream, the bridge and the meadow by the cave
├── cave.py             # map of the cave: its walls, pillars, embers, milk pails and cheeses
├── crete.py            # map of Crete: the shore, the hill, the palace and the yard before it
├── throne_hall.py      # map of the hall where Minos sits
├── bull_yard.py        # map of the yard in the middle of the palace, where people leap over bulls
├── labyrinth.py        # map of the labyrinth, drawn with signs
├── bull_leap.py        # how the bull runs, and when a player may leap over it
├── minotaur.py         # the fight with the Minotaur: its stages, how long they last, and how strong he is
├── seabed.py           # map of the bottom of the sea before the palace of Poseidon
├── homecoming.py       # the stages of the evening when Polyphemus comes home, and which tiles they close
├── polyphemus.py       # the blows of his club and the rocks: strength, area and pauses, which pillar stops a rock, and the smoke
├── profile.py          # a player's name, looks and keepsake, and what may be chosen
├── chat.py             # rules for messages between players
├── account.py          # what a good password is
├── skills.py           # the two strong blows of each weapon and the wave: strength, area and pauses
├── bees.py             # how the bees of the hollow tree chase whoever takes their wax
├── flock.py            # how much room a sheep takes
├── units.py            # strength of players and enemies: HP, speed, damage, keepsake bonuses
├── levels.py           # experience: what gives it, and what every level adds
├── quests.py           # the tasks: vegetables, the pitchfork, hay, the cyclops, the stone, the leader of the boars and the wolves
└── pathfinding.py      # A* search

server/
├── main.py             # entrypoint
├── app.py              # WebSocket route
├── game.py             # connects the worlds (one for every place) to the network, runs the clock
├── world.py            # one place and its rules: moving, fighting, dying, healing, coming back
├── enemy.py            # how the cyclops thinks
├── charger.py          # what boars and wolves share: steps, and the attack along a straight line
├── boar.py             # how a boar thinks: graze, scrape the ground, charge
├── boar_leader.py      # what their leader does differently: three charges in a row, calling for help
├── bull.py             # the bull in the yard: walks on the sand, and runs at those who learn to leap
├── minotaur.py         # when the Minotaur comes, how he fights, how his name stops him, and who has won
├── herd.py             # brings the boars and their leader, and gives the reward for them
├── bees.py             # whom the bees sting, and when they stop
├── flock.py            # the sheep in the meadow by the cave: they graze, walk a little and keep apart
├── homecoming.py       # Polyphemus comes home: firewood, his sheep, the stone, his club, and the talk and the morning after the fight
├── polyphemus.py       # how he fights: where he stands, whom he strikes, when he throws rocks, what he hears in the smoke, and how he spares his sheep
├── pack.py             # the wolves of the forest: they surround a player and attack in turn
├── lycaon.py           # when Lycaon comes after his pack, how he fights and when he leaves
├── invasion.py         # when he comes from the sea, and who has beaten him
├── storage.py          # saves everyone's accounts and characters in a file
├── passwords.py        # turns passwords into something that can be saved safely
├── attempts.py         # stops guessing of passwords
├── set_password.py     # for the owner of the server: a new password for someone who forgot theirs
├── messages.py         # message formats
└── config.py           # settings from environment variables

client/
├── main.py                 # entrypoint
├── dev.py                  # the same client, restarted whenever you save the code
├── config.py               # window, zoom, colors
├── core/                   # game rules on the client, no graphics
│   ├── key.py              # remembers on this computer who has signed in
│   ├── network.py          # WebSocket connection on a background thread
│   ├── pace.py             # keeps the time between frames even, and Python from looking through the whole world
│   ├── state.py            # local copy of the world, move prediction
│   ├── unit.py             # a player or an enemy and its smooth movement
│   ├── beast_unit.py        # a boar or a wolf, which attacks along a straight line
│   ├── bull_unit.py         # the bull: how it gains speed and slows down
│   ├── minotaur_unit.py    # the Minotaur, who runs like the bull until he hits a wall
│   ├── sheep_unit.py       # a sheep, which nobody can walk through
│   └── input.py            # turns keys and clicks into steps
├── world/                  # things you see on the map
│   ├── character.py        # animated 3D body of a player or an enemy
│   ├── bodies.py           # loads the hero models and uses their copies again
│   ├── looks.py            # colors, clothes and sizes of everyone
│   ├── speech_bubble.py    # what a player has just written, above the head
│   ├── name_tag.py         # a player's name above the head
│   ├── cleanup.py          # hides and removes things
│   ├── weapons.py          # pitchfork, club, trident, axe and one sword
│   ├── swords.py           # two swords, one for each hand
│   ├── directions.py       # turning a shaft or a blade toward something
│   ├── shell.py            # the seashell
│   ├── boulder.py          # the shape of the heavy stone
│   ├── health_bar.py       # HP bars and damage numbers
│   ├── house.py            # Aithra's house, see-through when the player is behind it
│   ├── campfire.py         # fire with logs to sit on
│   ├── cradle.py           # the basket with the child
│   ├── lantern.py          # the lantern of Aithra and its light
│   ├── castaway.py         # the body carried by the wave, getting up on the shore, and laying the weapon down
│   ├── leap_sign.py        # the ring that turns green when it is time to leap over the bull
│   ├── leap.py             # a player who flies over the bull, or whom it has thrown on the sand
│   ├── garden.py           # vegetable beds and a woven fence
│   ├── vegetables.py       # single cabbages, onions and turnips, and the basket
│   ├── animal.py           # what all 3D animals share: the body and its movements
│   ├── beast.py            # what those that fight share: wounds, the red line
│   ├── sheep.py            # the 3D sheep: grazing, looking around, walking, bleating
│   ├── boar.py             # the 3D boar: grazing, charging, dizzy
│   ├── wolf.py             # the 3D wolf: resting, snarling, leaping, biting
│   ├── lycaon.py           # the 3D leader of the wolves: he howls, stands up like a man, and when beaten lies down
│   ├── boat.py             # fishing boat on the beach
│   ├── fleece.py           # the sheepskin: a roll, and the sail of the boat
│   ├── hay.py              # loose hay that becomes neat stacks
│   ├── pieces.py           # sticks, boxes, stones and jars to build things from
│   ├── island.py           # ground, sea, rocks and ruins
│   ├── forest.py           # everything that is seen in the forest
│   ├── forest_ground.py    # how high, grassy and dark its land is
│   ├── forest_trees.py     # tall oaks and pines, and the hollow tree of the bees
│   ├── meadow.py           # the rock with the opening of the cave, flowers, and the huge stone
│   ├── rock_wall.py        # the shape and the look of high walls of rock
│   ├── rocks.py            # rocks that Polyphemus throws, their piles, and a pillar that breaks
│   ├── smoke.py            # the smoke of the fire that Polyphemus has struck
│   ├── cave.py             # the inside of the cave
│   ├── crete.py            # the shore and the hill of Crete in the evening
│   ├── crete_ground.py     # how high, grassy and dark its land is
│   ├── palace.py           # the palace of Minos, seen from the yard
│   ├── throne_hall.py      # the hall of Minos inside it
│   ├── bull_yard.py        # the yard behind the hall, with sand, steps for those who watch, and a gate
│   ├── labyrinth_door.py   # the grate of the labyrinth in that yard, and the room behind it
│   ├── labyrinth.py        # its dark walls, its door from inside, and what lies at the ends of blind ways
│   ├── wall_map.py         # a picture of those walls, so that light does not go through them
│   ├── torch.py            # the torch in the hand of a player, and its light
│   ├── mason_tools.py      # the hammer and the chisel of Daedalus
│   ├── bull_painting.py    # the picture of a leap over a bull on its wall
│   ├── bull.py             # the figure of the bull
│   ├── minotaur.py         # the figure of the Minotaur
│   ├── crowd.py            # the young people from Athens: simpler bodies, each with other clothes and hair
│   ├── ship.py             # the ship of Theseus with black sails
│   ├── whirlpool.py        # the hole in the sea that swallows the boat
│   ├── seabed.py           # the bottom of the sea: sand, rocks, grass and what lives there
│   ├── sea_palace.py       # the palace of Poseidon
│   ├── corals.py           # shapes of corals, sponges, shells, urchins and starfish
│   ├── dolphins.py         # the dolphins that show the way to the palace
│   ├── bubbles.py          # bubbles in the water, and the breath of a player
│   ├── light_shafts.py     # rays of light, in the forest and under water
│   ├── minoan.py           # what Cretans built and painted: red columns, stone horns, griffins, spirals
│   ├── firewood.py         # the logs that Polyphemus throws into it
│   ├── undergrowth.py      # ferns, dry leaves, mushrooms and mossy stones
│   ├── feathers.py         # feathers on the third path, and by the stream, and leaves that fall from the tree of Icarus
│   ├── sea.py              # the water around the island, also in a flood
│   ├── water_ring.py       # the wave that a player calls
│   ├── terrain.py          # how high and how grassy the land is at every place
│   ├── grass.py            # blades of grass
│   ├── plants.py           # bushes, cypresses, flowers, leaves
│   ├── sprays.py           # twigs, tufts and flowers from pictures made in Blender: crowns of trees, bushes, meadows
│   ├── jars.py             # painted clay jars, made in Blender
│   ├── butterflies.py      # butterflies over the flowers, and seeds in the sunlight
│   ├── tree.py             # olive tree in the middle of the map
│   ├── light.py            # sun, evening, moon, shadows, and the light of every other place
│   ├── fireflies.py        # small lights over the grass at night
│   ├── swarm.py            # bees in the air
│   ├── bush.py             # the bush into which Icarus falls
│   ├── wax.py              # combs of wax, in the tree and in the hand
│   ├── sounds.py           # plays sounds, quieter from far away
│   ├── storm.py            # dark light, rain and lightning while a cyclops is here
│   ├── post.py             # the straw post for practising in the forest
│   ├── trail.py            # the pale trace of a weapon in the air
│   ├── effects.py          # dust, drops, sparks, rings and a shaking camera
│   ├── gift_light.py       # the light from under the heavy stone
│   ├── textures.py         # loads the pictures of grass, sand, stone, wood, plants and jars
│   ├── noise_map.py        # random pattern for waves and patches of color
│   ├── meshes.py           # joins many small shapes into one, which is faster to draw
│   ├── shaders.py          # how surfaces look, runs on the graphics card
│   └── shapes.py           # simple shapes, map -> 3D coordinates
├── story/
│   ├── conversations.py    # what people say
│   └── tasks.py            # what the player has to do now
├── scenes/
│   ├── game_scene.py       # connects everything, camera
│   ├── speaker.py          # someone who stands in one place and talks with the players
│   ├── aithra.py           # the woman by the olive tree
│   ├── heracles.py         # the man with a lion skin in the forest
│   ├── icarus.py           # the young man with wings: falls out of a tree, sits under it, later lies in a bush, then waits by the boat, also on Crete
│   ├── feather_work.py     # the feathers of cranes by the stream, which Icarus needs
│   ├── flight.py           # Icarus gets up, runs, flies away and falls into a bush
│   ├── bee_work.py         # taking the wax, and the bees that chase the player to the stream
│   ├── ambience.py         # waves, gulls, the campfire, the storm, forest birds and the stream
│   ├── arrival.py          # the first night: a wave brings a basket, and Aithra finds it
│   ├── cyclops_attack.py   # his coming from the sea and his last words
│   ├── skill_effects.py    # what the strong blows of players shake and throw around
│   ├── cyclops_effects.py  # what shakes, splashes and flies around him
│   ├── garden_work.py      # which vegetable the player picks, and its way to the basket
│   ├── pitchfork.py        # the pitchfork by the house
│   ├── seashell.py         # the seashell on a stone by the sea, which calls a cyclops
│   ├── heavy_stone.py      # the stone in the west: too heavy at first, later it turns over
│   ├── inscription.py      # the words of Theseus under the stone
│   ├── collar.py           # what the player finds on the beaten leader of the boars
│   ├── entrance.py         # entering the game: the place is made part by part in the dark
│   ├── passage.py          # what every way to another place shares: the dark screen while it is made ready
│   ├── voyage.py           # sailing between the island, the forest and Crete
│   ├── doorway.py          # walking into the cave or the palace, and out
│   ├── dive.py             # diving from the shore of Crete to the bottom, and rising back
│   ├── minos.py            # the king of Crete: his talk, with the throw of the ring in the middle
│   ├── ring_return.py      # he gets the ring back, turns it and puts it on
│   ├── ariadne.py          # the daughter of Minos in the yard
│   ├── daedalus.py         # his hammer behind the grate of the labyrinth, and the talk with him
│   ├── theseus.py          # how he sits in the deepest room of the labyrinth, laughs, and talks
│   ├── bull_lesson.py      # what the player is told while they learn to leap over the bull
│   ├── thread_gift.py      # she tosses the ball of thread, and the player catches it
│   ├── thread_way.py       # the thread that lies where the player has walked in the labyrinth
│   ├── asterius.py         # the fight with the Minotaur: torches, stones, the hole in the roof and the stars
│   ├── athenians.py        # they sit behind Theseus, cheer before the palace, and sail away
│   ├── way_out.py          # the thread leads everybody out
│   ├── fly_over.py         # Daedalus and Icarus fly away over the shore
│   ├── homeward.py         # the end of the third chapter: sailing home, and the whirlpool
│   ├── amphitrite.py       # the queen of the sea before the palace
│   ├── ring_gift.py        # she gives the ring, and it floats to the player
│   ├── poseidon.py         # the father of the player comes out of the dark
│   ├── ring_throw.py       # he pulls the ring off his finger and throws it through the window
│   ├── fleece_gift.py      # Polyphemus throws his sheepskin, and the player picks it up
│   ├── departure.py        # the end of the second chapter: sailing to Crete with Icarus
│   ├── homecoming.py       # the evening in the cave: darkness, firewood, the rolling stone and everything that Polyphemus says
│   ├── polyphemus.py       # the fight with him: his club, the rocks, the smoke, the red signs, dust and sounds, and how he sits down beaten
│   ├── flood.py            # the sea goes silent, and a wave comes at the end of the story
│   └── hay_work.py         # which hay the player rakes
└── ui/
    ├── character_panel.py  # what the two windows below have in common
    ├── sign_in.py          # sign in, make an account or change the password
    ├── chat.py             # messages of players in the corner, and the line to write one
    ├── text_field.py       # a line to type in, also for passwords
    ├── character_list.py   # choose or delete a character
    ├── character_creator.py    # make a new character
    ├── conversation_window.py  # a conversation, line by line
    ├── pointer.py          # golden arrow that shows where to go
    ├── full_screen.py      # Alt+Enter or F11
    ├── frames.py           # dark panels with a golden edge, buttons and bars
    ├── picture.py          # the finished picture of the world: smooth edges, soft shadows in corners and a glow around fire
    ├── picture_shaders.py  # how these shadows and this glow are counted
    ├── loading.py          # black screen with a line while the game starts
    ├── curtain.py          # dark screen with a line of the story
    ├── night_sky.py        # the stars above the hole in the roof
    ├── skill_slots.py      # the strong blows, the wave and how long to wait for them
    └── hud.py              # status, your HP, HP of the cyclops, help

assets/models/hero.glb      # model of the men and the cyclops, made by tools/convert_hero.py
assets/models/boar.glb      # the wild boar, made by tools/convert_boar.py
assets/models/boar_leader.glb  # the leader of the herd, made by the same tool
assets/models/wolf.glb      # the wolf, made by tools/convert_wolf.py
assets/models/lycaon.glb    # Lycaon, the leader of the pack, made by the same tool
assets/models/sheep.glb     # a sheep of Polyphemus, made by tools/convert_sheep.py
assets/models/bull.glb      # the bull of Crete
assets/models/heroine.glb   # model of the women, made by tools/convert_heroine.py
assets/models/aithra.glb    # model of Aithra, made by the same script
assets/models/heracles.glb  # and of Heracles
assets/models/icarus.glb    # and of Icarus with his wings
assets/models/polyphemus.glb # model of Polyphemus, made by tools/convert_heroine.py
assets/models/minos.glb     # King Minos, made by the same script
assets/models/ariadne.glb   # and Ariadne, his daughter
assets/models/daedalus.glb  # and Daedalus, the father of Icarus
assets/models/theseus.glb   # Theseus with his wounded leg
assets/models/minotaur.glb  # the Minotaur, with the head of our bull
assets/models/athenian_man.glb   # the young men from Athens
assets/models/athenian_woman.glb # and the young women
assets/models/amphitrite.glb # Amphitrite, the queen of the sea
assets/models/poseidon.glb  # and Poseidon, the father of all players
assets/textures/            # surfaces, plants and the paint of jars, made by tools/make_textures.py, plant_pictures.py and make_jars.py
assets/sounds/              # made by tools/make_sounds.py, mostly from recordings of bigsoundbank.com (CC0)
assets/fonts/               # Alegreya for reading, Cinzel for names and titles (free, OFL license)
tools/make_sounds.py        # cuts the recordings; mixes the roar; makes the seashell, the storm, the owl and others from nothing
                            # wolves howl: National Park Service & MSU Acoustic Atlas / Jennifer Jerrett (public domain);
                            # growl: craigsmith, freesound.org/s/479633 (CC0); yelp: "DogYelp.wav" by TobiasKosmos, freesound.org/s/163280 (CC BY 4.0, cut and made lower);
                            # bees: Felix Blume, freesound.org/s/568218 and 569132 (CC0);
                            # sheep: Yuval, Garuda1982 and michaelperfect, freesound.org/s/210511, 428103, 710298 and 710299 (CC0)
tools/convert_hero.py       # Blender script (needs the MPFB extension too): Mixamo FBX -> game model
tools/new_heads.py          # a head with a real face for the man
tools/hero_outfit.py        # hair, beards and clothes
tools/convert_heroine.py    # Blender script: people made with the MPFB extension -> game models
tools/heroine_outfit.py     # her face, hair and clothes
tools/aithra_outfit.py      # Aithra's long dress and veil
tools/aithra_moves.py       # how she walks with the lantern and finds the basket
tools/heracles_outfit.py    # his muscles, beard and the skin of the lion
tools/heracles_moves.py     # how he stands with his club
tools/icarus_outfit.py      # curls, a tunic over one shoulder and unfinished wings
tools/icarus_moves.py       # how he sits under a tree, flies and falls
tools/minos_outfit.py       # his robe, cloak, beard, crown and ring
tools/ariadne_outfit.py     # her flounces, locks, golden band and ball of thread
tools/daedalus_outfit.py    # his felt cap, grey curls, leather apron and tools
tools/jewels.py             # golden beads, rings and bands for both
tools/amphitrite_outfit.py  # her thin dress, pearls, hair net and crown with the claws of a crab
tools/poseidon_outfit.py    # his beard, wreath and arm rings
tools/drapery.py            # the big cloth both of them wear: around the hips and over the shoulder
tools/poseidon_moves.py     # how he stands and walks with his trident
tools/polyphemus_outfit.py  # Polyphemus: his one eye, hair, beard and sheepskin
tools/polyphemus_moves.py   # how he stands, rolls the stone, takes his club, strikes with it, throws rocks, rubs his eye, listens and sits down
tools/hero_skills.py        # the six strong blows
tools/hero_wave.py          # how a player calls the wave
tools/hero_leap.py          # how a player leaps over the bull, and how they fall when it throws them
tools/hero_catch.py         # how a player catches a small thing and puts it behind the belt
tools/hero_torch.py         # how a player stands and runs with a torch
tools/amphitrite_moves.py   # how she gives the ring
tools/ariadne_moves.py      # how she takes the ball of thread from her belt and tosses it
tools/daedalus_moves.py     # how he cuts a stone, listens and lowers his head
tools/theseus_outfit.py     # his hair cut in front, torn tunic, bandage and sandals
tools/theseus_moves.py      # how he sits against the wall, laughs, and holds his leg
tools/minotaur_outfit.py    # the head of a bull on the body of a man
tools/minotaur_moves.py     # how he runs, hits a wall, breaks a pillar, listens, looks at the sky and lies down
tools/athenian_outfit.py    # simple tunics
tools/athenian_moves.py     # sitting in the dark, and cheering
tools/minos_moves.py        # how he takes off his ring and throws it
tools/hero_moves.py         # standing, running, working and fighting, the same for both
tools/convert_boar.py       # makes the boar from "Bristled Wild Boar" by iRahulRajput (Sketchfab, CC BY 4.0)
tools/boar_body.py          # its smaller body, tusks and bones
tools/boar_leader.py        # what the leader has: mane, scars, long tusks and a bronze collar
tools/boar_moves.py         # its walking, running, digging, charging and falling
tools/convert_sheep.py      # makes the sheep from "Sheep" by kenchoo (Sketchfab, CC BY 4.0), who used "Nz Inbred Sheep" by MightyGangsta13 (CC BY 4.0)
tools/sheep_body.py         # its smoother body and where its bones are
tools/sheep_moves.py        # its standing, grazing, walking and bleating
tools/convert_bull.py       # makes the bull from "bull walk cycle" by Lucy Greenhill (Leafalu, also C44t, on Sketchfab, CC BY 4.0)
tools/bull_body.py          # how it stands, its horns, eyes, tail and bones
tools/bull_paint.py         # its cream hide with brown patches, like on the walls of Knossos
tools/bull_moves.py         # its standing, walking, running and scraping the sand
tools/animal_bones.py       # puts bones into the boar, the sheep and the bull
tools/animal_moves.py       # how their legs find the ground
tools/convert_wolf.py       # makes the wolf from "Gray Wolf (Northwestern Wolf) Rigged, Animated" by Animal Animator (animalanimator.com, CC BY 4.0)
tools/wolf_body.py          # its smaller body and fewer tufts of hair
tools/wolf_leader.py        # makes old Lycaon of it: a mane, grey fur, scars, a torn ear and the eyes of a man
tools/scars.py              # paints the scars of both leaders, the boar and the wolf
tools/wolf_moves.py         # its leap, being hurt and falling; the other movements came with the model
tools/check.py              # before a commit: no passwords, no forgotten files, all tests pass
tools/hero_death.py         # how everyone falls
tools/hero_work.py          # raking, picking vegetables and taking the pitchfork, copied from recordings
tools/hero_poses.py         # bends elbows and knees, keeps hands on the pitchfork
tools/recorded/             # recorded movements of real people
tools/recordings.py         # reads those recordings
tools/follow_recording.py   # makes our people move the same way
tools/export_model.py       # saves a finished model for the game
tools/make_textures.py      # Blender script that makes the textures
tools/plant_pictures.py     # models twigs, grass and flowers and takes pictures of them (Blender 5.3)
tools/make_jars.py          # models and paints the clay jars (Blender 5.3)
tools/make_fonts.py         # makes the fonts bolder
docs/                       # the story, the plan and what ancient sources say, in Lithuanian
tests/
```

The server decides where everyone is, who gets hurt and who dies. The client moves its own player immediately and corrects itself
if the server's reply disagrees.

## Thanks

The recordings of running, standing and working come from mocap.cs.cmu.edu (Carnegie Mellon University).
The database was created with funding from NSF EIA-0196217.
