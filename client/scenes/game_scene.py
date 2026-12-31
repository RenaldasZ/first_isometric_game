from math import floor, hypot

from ursina import Entity, Text, Vec3, camera, clamp, color, held_keys, invoke, mouse, scene, time, window

from client.config import (
    CAVE_ZOOM_MAX, CRETE_ZOOM_MAX, SEABED_ZOOM_MAX, YARD_ZOOM_MAX, ENEMY_COLOR, FOREST_ZOOM_MAX, GOLD_COLOR, HALL_ZOOM_MAX, LABYRINTH_ZOOM_MAX,
    LOCAL_PLAYER_COLOR, OTHER_PLAYER_COLOR, ZOOM_MAX, ZOOM_MIN, ZOOM_START,
)
from client.core.input import MoveControls
from client.core.key import SignIn
from client.core.network import Network
from client.core.pace import forget_building
from client.core.state import GameState
from client.core.unit import Unit
from client.scenes import homeward
from client.scenes.aithra import Aithra
from client.scenes.ambience import Ambience
from client.scenes.ariadne import Ariadne, AriadneOnCrete
from client.scenes.asterius import Asterius
from client.scenes.athenians import AtheniansInDark, AtheniansOnCrete
from client.scenes.arrival import Arrival
from client.scenes.bee_work import BeeWork
from client.scenes.bull_lesson import BullLesson
from client.scenes.collar import Collar
from client.scenes.cyclops_attack import CyclopsAttack
from client.scenes.cyclops_effects import CyclopsEffects
from client.scenes.daedalus import Daedalus
from client.scenes.dive import Dive, is_over_deep
from client.scenes.doorway import Doorway
from client.scenes.departure import Departure
from client.scenes.entrance import Entrance
from client.scenes.feather_work import FeatherWork
from client.scenes.flood import Flood
from client.scenes.garden_work import GardenWork
from client.scenes.hay_work import HayWork
from client.scenes.heavy_stone import HeavyStone
from client.scenes.heracles import Heracles
from client.scenes.homecoming import VIEW as HOMECOMING_VIEW

from client.scenes.fly_over import VIEW as FLY_OVER_VIEW
from client.scenes.fly_over import FlyOver
from client.scenes.homecoming import Homecoming
from client.scenes.icarus import Icarus, IcarusOnCrete
from client.scenes.inscription import Inscription
from client.scenes.pitchfork import Pitchfork
from client.scenes.seashell import Seashell
from client.scenes.skill_effects import show_landed
from client.scenes.amphitrite import Amphitrite
from client.scenes.minos import Minos
from client.scenes.poseidon import Poseidon
from client.scenes.speaker import Speaker
from client.scenes.theseus import Theseus, TheseusOnCrete
from client.scenes.thread_way import ThreadWay
from client.scenes.voyage import Voyage
from client.scenes.way_out import WayOut
from client.story.conversations import CHAPTER_ENDS
from client.ui.character_creator import CharacterCreator
from client.ui.character_list import CharacterInfo, CharacterList
from client.ui.chat import Chat
from client.ui.curtain import Curtain
from client.ui.frames import Frame
from client.ui.hud import Hud
from client.ui.lettering import load_fonts
from client.ui.loading import Loading
from client.ui.pointer import Pointer
from client.ui.sign_in import ChangePasswordWindow, PasswordWindow, SignInWindow
from client.ui.skill_slots import KEYS
from client.world.bodies import prepare_bodies, prepare_body
from client.world.beast import Beast
from client.world.boar import Boar, BoarLeader, prepare_boars
from client.world.boat import Boat
from client.world.bubbles import Breath
from client.world.butterflies import Butterflies
from client.world.campfire import Campfire
from client.world.castaway import WAKES_UP_IN
from client.world.cave import OPENING_HEIGHT, OPENING_X, Cave
from client.world.character import Character
from client.world.cleanup import destroy_all, let_rest, set_enabled, set_shown
from client.world.bull import Bull
from client.world.bull_yard import DOOR_HEIGHT as YARD_DOOR_HEIGHT
from client.world.bull_yard import BullYard
from client.world.crete import Crete
from client.world.crete_ground import crete_height
from client.world.effects import CameraShake
from client.world.fireflies import Fireflies, meadow_tiles
from client.world.forest import Forest
from client.world.garden import Garden
from client.world.health_bar import show_number
from client.world.house import House
from client.world.island import Island
from client.world.labyrinth import DOOR_HIGH, Labyrinth
from client.world.labyrinth_door import HEIGHT as GRATE_HEIGHT
from client.world.lantern import put_out
from client.world.light import Daylight
from client.world.looks import AFTER_BLOW
from client.world.lycaon import Lycaon
from client.world.minotaur import Minotaur
from client.world.palace import DOOR_HEIGHT
from client.world.post import Post
from client.world.seabed import Seabed
from client.world.shapes import Relief, flat_ground, ground_at, slope_at, stand_on, to_3d
from client.world.sheep import Sheep
from client.world.sounds import sounds
from client.world.storm import Storm
from client.world.terrain import ground_height
from client.world.textures import load_textures
from client.world.throne_hall import ThroneHall
from client.world.tree import OliveTree
from client.world.wolf import Wolf
from shared.cave import OPENING_Y
from shared.bull_yard import LABYRINTH_DOOR, LABYRINTH_WAY, YARD_DOOR
from shared.crete import DIVE_TILE, PALACE_DOOR, PALACE_FRONT
from shared.forest import CAVE_DOOR, CAVE_X, CLEARING, FEATHERS, ICARUS_TILE, PATHS, POST_TILE, WAX_TILE, WOLF_DEN, rock_foot
from shared.places import PLACES, Door
from shared.profile import MAX_CHARACTERS
from shared.quests import (
    HEAVE_TIME, LIFT_LEVEL, LIFT_TIME, PICK_TIME, STROKE_TIME, Quest, blow_time, gather_time, home_of, is_silent, picking_place, place_of, wax_time,
)
from shared.skills import SKILLS, WAVE, WAVE_SLOT, Skill, skill_of
from shared.seabed import AMPHITRITE_TILE, MIDDLE, RISE_TILE, seabed_height
from shared.labyrinth import WAY_OUT, is_deep
from shared.throne_hall import HALL_DOOR, YARD_WAY
from shared.units import SLAM_REACH, distance, in_reach
from shared.world import (
    AITHRA_TILE, GRID_HEIGHT, GRID_WIDTH, HAY_TILES, HEAVE_TILE, PITCHFORK_TILE, SPAWN_TILE, TREE_TILE, VEGETABLES,
    PlaceName, Tile, in_bounds, neighbor, tiles_of,
)

ATTACK_STANDSTILL = 0.4  # seconds the player stands still after starting an attack, if AFTER_BLOW does not say otherwise
CAMERA_DISTANCE = 60  # tiles from the player
VIEW_DEPTH = 200  # tiles from the camera
SEEN_FROM = 1.8, 8.0  # times the height of the picture, and tiles, along x and y together: farther figures and their shadows are not in it
RETRY_DELAY = 2.0  # seconds
HERD_SIZE = 5  # boars that are usually on the island
PACK_SIZE = 4  # wolves in the forest
FLOCK_SIZE = 6  # sheep in the meadow
SEES_ENEMY_AT = 5.0  # tiles; no arrow is needed any more
FIGHT_VIEW = 0.5  # 0 = the camera looks at the player, 1 = at the enemy
FIGURES = {"boar": Boar, "boar_leader": BoarLeader, "wolf": Wolf, "lycaon": Lycaon, "sheep": Sheep, "bull": Bull, "minotaur": Minotaur}  # everyone else is a Character
STOMP_SHAKE = 0.14  # tiles
STOMP_FELT = 14.0  # tiles
ENDING_FADE, ENDING_DARK = 1.6, 8.0  # seconds
GLANCE_TIME = 1.2  # seconds for the camera to reach the cyclops in the sea, or the collar
COLLAR_VIEW = 1.8  # map tiles from top to bottom, when the camera is close to the collar
FLOOD_VIEW = 25.0  # the same, when it shows the wave
CARRIED_VIEW = 12.0  # and when the second wave takes the player
FLOOD_GLANCE_TIME = 3.5  # seconds
FLIGHT_VIEW = 9.5  # tiles from top to bottom, while Icarus flies
FAR_SHORE = (12.0, 12.0)  # tile; the wave comes from there
DRIFT_FOLLOWED = 0.6  # how much of the way in the water the camera goes too
DRIFT_AGAIN_AFTER = 1.0  # seconds, if the server has not answered
CLEARING_SEEN_FROM = 5.0  # tiles
OTHER_TORCH_SEEN = 24.0  # tiles
POST_SEEN_FROM = 2.3  # tiles; nearer than this the player is told the keys of the strong blows
LEAP_WAITS = 0.2  # seconds: the player stands still until the server has answered
SKILL_WAITS = 0.5  # seconds: a key pressed a little too early is not forgotten
DOORS: dict[tuple[PlaceName, PlaceName], tuple[Vec3, float]] = {  # from where to where they lead: where they are, and how high
    ("forest", "cave"): (Vec3(CAVE_X, 0, -rock_foot(CAVE_X)), OPENING_HEIGHT),
    ("cave", "forest"): (Vec3(OPENING_X, 0, -OPENING_Y), OPENING_HEIGHT),
    ("crete", "throne"): (Vec3(PALACE_DOOR[0] + 0.5, crete_height(0, -PALACE_DOOR[1]), -PALACE_DOOR[1]), DOOR_HEIGHT),
    ("throne", "crete"): (Vec3(HALL_DOOR[0] + 0.5, 0, -HALL_DOOR[1] - 1.6), 1.6),
    ("throne", "yard"): (Vec3(YARD_WAY[0] + 1.6, 0, -YARD_WAY[1] - 0.5), 1.8),
    ("yard", "throne"): (Vec3(YARD_DOOR[0], 0, -YARD_DOOR[1] - 0.5), YARD_DOOR_HEIGHT),
    ("yard", "labyrinth"): (Vec3(LABYRINTH_WAY[0] + 1.1, 0, -LABYRINTH_WAY[1]), GRATE_HEIGHT),
    ("labyrinth", "yard"): (Vec3(WAY_OUT[0], 0, -WAY_OUT[1] - 1), DOOR_HIGH),
}
CRETAN_PLACES = ("crete", "throne", "yard", "labyrinth", "seabed")
SEES_PALACE_FOR, PALACE_VIEW = 4.5, 19.0  # seconds after it is light again, and tiles from top to bottom
LOOKS_AT_PALACE = (PALACE_DOOR[0] + 1.5, PALACE_FRONT + 5.0)
SEA_PALACE_VIEW, LOOKS_AT_SEA_PALACE = 19.0, (MIDDLE + 1.0, 22.0)  # while the player sinks to the bottom
AIMS_FARTHER = 1.5  # tiles beyond the reach of a strong blow in which the player still turns to an enemy

REFUSALS = {
    "account_taken": "Paskyra tokiu vardu jau yra. Sugalvok kitą vardą.",
    "wrong_password": "Vardas arba slaptažodis netinka.",
    "too_often": "Per daug bandymų. Palauk penkias minutes.",
    "failed": "Serveriui nepavyko. Pabandyk dar kartą.",
    "name_taken": "Toks vardas saloje jau yra. Sugalvok kitą.",
    "too_many": f"Daugiau nei {MAX_CHARACTERS} personažų turėti negalima.",
    "playing": "Šis personažas jau žaidžia kitame lange.",
    "unknown": "Tokio personažo nebėra.",
}


def crete_height_on_map(x: float, y: float) -> float:
    return crete_height(x, -y)


RELIEFS: dict[PlaceName, Relief] = {"crete": crete_height_on_map, "seabed": seabed_height}  # the other places are flat


class GameScene(Entity):
    """The running game. Ursina calls update() every frame and input() for every key press."""

    def __init__(self, network: Network) -> None:
        super().__init__()
        self.network = network
        self.state = GameState()
        self.controls = MoveControls()
        self.characters: dict[str, Character | Beast] = {}
        self.stands_until = 0.0  # the player does not walk while a blow is starting
        self.skills_ready_at = [0.0, 0.0, 0.0]  # when each of the strong blows and the wave may be used again
        self.knew_wave = True  # in the last frame
        self.wanted_skill: tuple[int, float] | None = None  # its key was pressed; until when it is worth waiting
        self.hands_free_at = 0.0  # when the next attack or stroke may start
        self.seen_xp = 0

        # Before the game, there is a menu instead of the HUD.
        self.own_characters: list[CharacterInfo] = []
        self.news = ""  # what the list of characters should say when it opens
        self.menu: PasswordWindow | CharacterList | CharacterCreator | None = None
        self.hud: Hud | None = None
        self.chat: Chat | None = None  # there is one together with the HUD

        # The isometric view: no perspective, looking down along the map's diagonal.
        camera.orthographic = True
        # The usual depth of 10000 is not exact enough for thin things: eyelids and eyebrows would flicker.
        camera.orthographic_lens.set_near_far(1, VIEW_DEPTH)
        camera.fov = ZOOM_START
        camera.rotation = (30, -45, 0)
        self._look_at((GRID_WIDTH / 2, GRID_HEIGHT / 2))

        load_fonts()
        loading = Loading()
        for load in (load_textures, prepare_bodies, lambda: prepare_boars(HERD_SIZE), sounds.load):
            load()
            loading.show_frame()
        self.storm = Storm()
        self.shake = CameraShake()
        self._build_island(loading)
        self.forest: Forest | None = None  # it takes some seconds to grow, so only when somebody comes there
        self.heracles: Heracles | None = None  # the same
        self.icarus: Icarus | None = None  # the same
        self.feather_work: FeatherWork | None = None  # the same
        self.bee_work: BeeWork | None = None  # the same
        self.wolves_made = 0  # and the same
        self.is_lycaon_made = False
        self.sheep_made = 0
        self.post: Post | None = None  # the same
        self.cave: Cave | None = None  # the same
        self.is_giant_made = False
        self.crete: Crete | None = None  # the same
        self.icarus_on_crete: IcarusOnCrete | None = None  # the same
        self.throne_hall: ThroneHall | None = None  # the same
        self.minos: Minos | None = None  # the same
        self.bull_yard: BullYard | None = None  # the same
        self.ariadne: Ariadne | None = None  # the same
        self.daedalus: Daedalus | None = None  # the same
        self.is_bull_made = False
        self.labyrinth: Labyrinth | None = None  # the same
        self.theseus: Theseus | None = None  # the same
        self.thread_way = ThreadWay()
        self.is_minotaur_made = False
        self.athenians: AtheniansInDark | None = None  # the same
        self.athenians_on_crete: AtheniansOnCrete | None = None  # the same
        self.theseus_on_crete: TheseusOnCrete | None = None  # the same
        self.ariadne_on_crete: AriadneOnCrete | None = None  # the same
        self.fly_over: FlyOver | None = None  # the same
        self.way_out = WayOut(on_leave=network.send_lead, prepare=self._prepare_place)
        self.homeward = homeward.Homeward(on_leave=network.send_go_home)
        self.asterius = Asterius(self.shake)
        self.bull_lesson = BullLesson()
        self.seabed: Seabed | None = None  # the same
        self.amphitrite: Amphitrite | None = None  # the same
        self.poseidon: Poseidon | None = None  # the same
        self.breaths: dict[str, Breath] = {}  # of everybody who is under water
        self.landed_at: float | None = None  # when the boat came to Crete for the first time; None = the camera has already shown the palace
        self.ready_places: set[PlaceName] = set()  # those that were made during the game
        self.shown_place: PlaceName = "island"
        self.has_seen_clearing = False
        self.voyage = Voyage(on_leave=network.send_sail, prepare=self._prepare_place)
        self.doorway = Doorway(on_leave=network.send_door, prepare=self._prepare_place)
        self.dive = Dive(on_leave=network.send_dive, prepare=self._prepare_place)
        self.entrance = Entrance(prepare=self._prepare_place)
        self.departure = Departure(on_depart=network.send_depart, prepare=self._prepare_place)
        self.ambience = Ambience()
        self.effects: dict[str, CyclopsEffects] = {}
        self.attack = CyclopsAttack()
        self.homecoming = Homecoming(self.shake)
        self.fight_view = (0.0, 0.0)  # how far the camera moved from the player toward the enemy
        self.glance = 0.0  # 0: the camera is at the player, 1: at the cyclops who comes ashore
        self.glanced_at: tuple[float, float] = SPAWN_TILE
        self.inscription = Inscription()
        self.collar = Collar()
        self.usual_view = ZOOM_START  # what the camera showed before it came close to the collar, or went far to show the wave
        self.closeness = 0.0  # 1: it is there
        self.special_view = COLLAR_VIEW
        self.shown_quest = Quest()  # the screen does not tell what the player is going to find
        self.pointer = Pointer()
        self.daylight = Daylight()
        self.flood = Flood(self.island.sea, self.shake)
        self.ending: Curtain | None = None  # the darkness after the wave
        self.drifts_at: float | None = None  # when to tell the server (again) that the wave took the player
        self.waking = False
        self.wakes_since: float | None = None
        self.arrival: Arrival | None = None  # the night before the character is made
        put_out()
        pale = color.rgba(1.0, 0.93, 0.72, 0.75)
        self.hover_marker = Frame(scene, (0.94, 0.94), fill=color.rgba(1, 0.95, 0.8, 0.10), line_color=pale, line=0.022, rotation_x=90, enabled=False)
        self.hover_marker.resize((0.94, 0.94), 0.14)
        self.notice = Text("Jungiamasi prie serverio...", origin=(0, 0), scale=2)
        loading.finish()
        forget_building()

    # --- The places ---

    def _build_island(self, loading: Loading) -> None:
        before = list(scene.children)
        self.island = Island()
        loading.show_frame()
        self.tree = OliveTree(TREE_TILE)
        self.house = House()
        self.campfire = Campfire()
        Garden()
        self.boat = Boat()
        self.aithra = Aithra(on_talked=self.network.send_talk)
        self.pitchfork = Pitchfork()
        self.seashell = Seashell()
        loading.show_frame()
        self.stone = HeavyStone(self.shake)
        self.garden_work = GardenWork()
        self.hay = HayWork()
        self.fireflies = Fireflies()
        self.butterflies = Butterflies(meadow_tiles(), 26, ground_height)
        self.things: dict[PlaceName, list[Entity]] = {"forest": [], "cave": [], "crete": [], "throne": [], "yard": [], "labyrinth": [], "seabed": []}  # what belongs to each place
        self.things["island"] = [thing for thing in scene.children if thing not in before]
        for thing in self.things["island"]:
            let_rest(thing)

    @property
    def is_on_island(self) -> bool:
        return self.shown_place == "island"

    @property
    def is_in_forest(self) -> bool:
        return self.shown_place == "forest"

    @property
    def is_on_crete(self) -> bool:
        return self.shown_place == "crete"

    def _show_place(self, name: PlaceName) -> None:
        """Everything of the other places disappears, and nobody can meet what is there."""
        if name == self.shown_place:
            return
        self.landed_at = time.monotonic() if name == "crete" and self.departure.is_under_way else None
        self.shown_place = name
        self._forget_plans()
        self.thread_way.forget()
        self.asterius.forget(self.daylight)
        self.state.has_seen_depth = False
        put_out()
        self.campfire.relight()  # the fires of all places share one number, and the wave may have put it out
        while not self._prepare_place(name):
            pass  # the player has entered the game right here, so there is nothing else to show
        for place, things in self.things.items():
            for thing in things:
                set_shown(thing, place == name)
        stand_on(RELIEFS.get(name))
        self.controls.blocked = PLACES[name].blocked
        self.daylight.go_to(name)
        self.storm.stop()
        self.fight_view = (0.0, 0.0)
        camera.fov = min(camera.fov, self._zoom_max)

    def _prepare_place(self, name: PlaceName) -> bool:
        """Is it ready to be shown? If not, make one more part of it."""
        if name == "island":
            return True
        before = list(scene.children)
        make_part = {
            "forest": self._make_part_of_forest, "cave": self._make_part_of_cave, "crete": self._make_part_of_crete, "throne": self._make_part_of_hall,
            "yard": self._make_part_of_yard, "seabed": self._make_part_of_seabed, "labyrinth": self._make_part_of_labyrinth,
        }[name]
        with flat_ground():  # the player may still stand on a hill
            is_ready = make_part()
        new_things = [thing for thing in scene.children if thing not in before]
        for thing in new_things:
            set_shown(thing, False)
            let_rest(thing)
        self.things[name] += new_things
        if is_ready and name not in self.ready_places:
            self.ready_places.add(name)
            forget_building()
        return is_ready

    def _make_part_of_cave(self) -> bool:
        """Was it the last one?"""
        if not self.cave:
            self.cave = Cave()
        elif not self.cave.is_grown:
            self.cave.grow()
        elif not self.is_giant_made:
            self.is_giant_made = True
            prepare_body("polyphemus")
        elif self.sheep_made < FLOCK_SIZE:  # those of the meadow have the same bodies
            self.sheep_made += 1
            Sheep.prepare(self.sheep_made)
        else:
            return True
        return False

    def _make_part_of_crete(self) -> bool:
        if not self.crete:
            self.crete = Crete()
        elif not self.crete.is_grown:
            self.crete.grow()
        elif not self.icarus_on_crete:
            self.icarus_on_crete = IcarusOnCrete(on_talked=self.network.send_talk)
        elif not self.ariadne_on_crete:
            self.theseus_on_crete = TheseusOnCrete(on_talked=self.network.send_talk)
            self.ariadne_on_crete = AriadneOnCrete(on_talked=self.network.send_talk)
        elif not self.fly_over:
            self.fly_over = FlyOver()
        elif not self.athenians_on_crete:
            self.athenians_on_crete = AtheniansOnCrete()
        elif not self.athenians_on_crete.crowd.is_whole:
            self.athenians_on_crete.add_person()
        else:
            return True
        return False

    def _make_part_of_hall(self) -> bool:
        if not self.throne_hall:
            self.throne_hall = ThroneHall()
        elif not self.throne_hall.is_grown:
            self.throne_hall.grow()
        elif not self.minos:
            self.minos = Minos(on_talked=self.network.send_talk)
        else:
            return True
        return False

    def _make_part_of_yard(self) -> bool:
        if not self.bull_yard:
            self.bull_yard = BullYard()
        elif not self.bull_yard.is_grown:
            self.bull_yard.grow()
        elif not self.ariadne:
            self.ariadne = Ariadne(on_talked=self.network.send_talk)
        elif not self.daedalus:
            self.daedalus = Daedalus(on_talked=self.network.send_talk)
        elif not self.is_bull_made:
            self.is_bull_made = True
            Bull.prepare(1)
        else:
            return True
        return False

    def _make_part_of_labyrinth(self) -> bool:
        if not self.labyrinth:
            self.labyrinth = Labyrinth()
        elif not self.labyrinth.is_grown:
            self.labyrinth.grow()
        elif not self.theseus:
            self.theseus = Theseus(on_talked=self.network.send_talk, on_leave=lambda: self.way_out.begin(self.state.quest))
        elif not self.is_minotaur_made:
            self.is_minotaur_made = True
            Minotaur.prepare(1)
        elif not self.athenians:
            self.athenians = AtheniansInDark()
        elif not self.athenians.crowd.is_whole:
            self.athenians.add_person()
        else:
            return True
        return False

    def _make_part_of_seabed(self) -> bool:
        if not self.seabed:
            self.seabed = Seabed()
        elif not self.seabed.is_grown:
            self.seabed.grow()
        elif not self.amphitrite:
            self.amphitrite = Amphitrite(on_talked=self.network.send_talk)
        elif not self.poseidon:
            self.poseidon = Poseidon(on_talked=self.network.send_talk)
        else:
            return True
        return False

    def _make_part_of_forest(self) -> bool:
        if not self.forest:
            self.forest = Forest()
        elif not self.forest.is_grown:
            self.forest.grow()
        elif not self.heracles:
            self.heracles = Heracles(on_talked=self.network.send_talk)
            self.post = Post()
        elif not self.icarus:
            self.icarus = Icarus(on_talked=self.network.send_talk)
            self.feather_work = FeatherWork()
            self.bee_work = BeeWork()
        elif self.wolves_made < PACK_SIZE:
            self.wolves_made += 1
            Wolf.prepare(self.wolves_made)
        elif not self.is_lycaon_made:
            self.is_lycaon_made = True
            Lycaon.prepare(1)
        elif self.sheep_made < FLOCK_SIZE:
            self.sheep_made += 1
            Sheep.prepare(self.sheep_made)
        else:
            return True
        return False

    @property
    def speakers(self) -> tuple[Speaker, ...]:
        """Who can be talked to in this place."""
        if self.is_on_island:
            return (self.aithra,)
        if self.shown_place == "throne":
            return (self.minos,)
        if self.shown_place in ("crete", "labyrinth", "yard", "seabed"):
            quest = self.state.quest
            here = {
                "crete": (self.icarus_on_crete, self.theseus_on_crete, self.ariadne_on_crete), "labyrinth": (self.theseus,),
                "yard": (self.ariadne, self.daedalus), "seabed": (self.amphitrite, self.poseidon),
            }[self.shown_place]
            return tuple(speaker for speaker in here if home_of(speaker.who, quest) == self.shown_place and not is_silent(speaker.who, quest))
        if not self.is_in_forest:
            return ()
        return (self.heracles, self.icarus) if self.state.quest.knows_third_path and not self.state.quest.has_departed else (self.heracles,)

    @property
    def speaker(self) -> Speaker | None:
        """The one who talks now, or the nearest of them."""
        player = self.state.player
        return min(self.speakers, key=lambda s: (not s.is_talking, distance(s.unit.tile, player.tile) if player else 0), default=None)

    @property
    def _zoom_max(self) -> int:
        return {
            "island": ZOOM_MAX, "forest": FOREST_ZOOM_MAX, "cave": CAVE_ZOOM_MAX, "crete": CRETE_ZOOM_MAX, "throne": HALL_ZOOM_MAX,
            "yard": YARD_ZOOM_MAX, "seabed": SEABED_ZOOM_MAX, "labyrinth": LABYRINTH_ZOOM_MAX,
        }[self.shown_place]

    # --- Before the game ---

    def _show_sign_in(self, old_characters: list[str]) -> None:
        """The server does not know who we are."""
        if self.network.character_id:  # for example, the password was changed during the game
            self.own_characters = []
            self._leave_game(is_signed_in=False)
        self._end_arrival()
        if isinstance(self.menu, SignInWindow):  # it was a new connection; keep what is already typed
            self.menu.refuse("")
            return
        last = self.network.keys.sign_in
        self._set_menu(SignInWindow(
            last.name if last else "", is_new=last is None, old_characters=old_characters,
            on_sign_in=lambda name, password: self._request(self.network.send_sign_in(name, password)),
            on_register=lambda name, password: self._request(self.network.send_register(name, password)),
        ))

    def _show_change_password(self) -> None:
        self._set_menu(ChangePasswordWindow(
            self.network.keys.sign_in.name,
            on_change=lambda old, new: self._request(self.network.send_change_password(old, new)),
            on_leave=self._show_list,
        ))

    def _sign_out(self) -> None:
        self._request(self.network.send_sign_out())

    def _show_list(self) -> None:
        self._end_arrival()
        self._set_menu(CharacterList(
            self.own_characters,
            on_play=self._play,
            on_new=self._show_creator,
            on_delete=lambda character_id: self._request(self.network.send_delete(character_id)),
            on_sign_out=self._sign_out,
            on_change_password=self._show_change_password,
        ))
        self.menu.show_news(self.news)
        self.news = ""

    def _play(self, character_id: str) -> None:
        """Enter the game with this character."""
        if self.entrance.is_under_way:
            return  # clicked twice
        place = next(c.place for c in self.own_characters if c.id == character_id)
        if self._prepare_place(place):
            self._request(self.network.send_play(character_id))
        else:
            self.entrance.begin(place, on_ready=lambda: self._request(self.network.send_play(character_id)))

    def _show_creator(self) -> None:
        """The story begins: first the night when the sea brings a basket, and then the window."""
        if self.arrival and not self.arrival.is_playing:
            self._open_creator()
        elif not self.arrival:
            self.arrival = Arrival(
                self.island.sea, self.storm, self.shake, self.daylight, self.aithra.character,
                on_begin=lambda: self._set_menu(None), on_end=self._open_creator,
            )

    def _end_arrival(self) -> None:
        if self.arrival:
            self.arrival.remove()
            self.arrival = None
            sounds.stop()

    def _open_creator(self) -> None:
        self._set_menu(CharacterCreator(
            on_finish=lambda profile: self._request(self.network.send_create(profile)),
            on_leave=self._show_list if self.own_characters else self._sign_out,
            leave_text="Atgal" if self.own_characters else "Atsijungti",
        ))

    def _set_menu(self, menu: PasswordWindow | CharacterList | CharacterCreator | None) -> None:
        if self.menu:
            self.menu.remove()
        self.menu = menu
        self.notice.enabled = False

    def _request(self, was_sent: bool) -> None:
        if not was_sent:
            self._refuse("Nėra ryšio su serveriu. Pabandyk po akimirkos.")

    def _refuse(self, reason: str) -> None:
        if isinstance(self.menu, PasswordWindow | CharacterCreator):
            self.menu.refuse(reason)
        elif self.menu:
            self.menu.show_error(reason)

    def _receive(self, message: dict) -> None:
        """A message from the server: about the menu, or about the world."""
        match message["type"]:
            case "signed_out":
                self._show_sign_in(message["old_characters"])
            case "signed_in":
                self.network.keys.save(SignIn(message["name"], message["key"]))
                if isinstance(self.menu, ChangePasswordWindow):
                    self.news = "Slaptažodis pakeistas."
            case "characters":
                self._receive_characters(
                    [CharacterInfo.from_message(info) for info in message["characters"]]
                )
            case "refused" if self.network.character_id and message["reason"] == "playing":
                # After a lost connection, the server may need time to notice that we had left.
                invoke(self.network.send_play, self.network.character_id, delay=RETRY_DELAY)
            case "refused" if self.network.character_id:
                self._leave_game()
            case "refused" if message["reason"] == "wrong_password" and isinstance(self.menu, ChangePasswordWindow):
                self._refuse("Dabartinis slaptažodis netinka.")
            case "refused":
                self._refuse(REFUSALS[message["reason"]])
            case "init":
                self.state.apply_message(message)
                self.seen_xp = self.state.xp
                if not self.network.character_id:
                    self.network.character_id = message["client_id"]
                    self._enter_game()
            case _:
                self.state.apply_message(message)

    def _receive_characters(self, characters: list[CharacterInfo]) -> None:
        self.own_characters = characters
        if self.network.character_id:
            return  # already playing, this was only a new connection
        if self.arrival and self.arrival.is_playing:
            return  # the story has begun
        if isinstance(self.menu, CharacterCreator | ChangePasswordWindow) and not self.menu.is_waiting:
            return  # do not disturb someone who is typing
        if characters:
            self._show_list()
        else:
            self._show_creator()

    def _enter_game(self) -> None:
        if isinstance(self.menu, CharacterCreator):
            Curtain("Praėjo aštuoniolika metų...", when_dark=self._start_game)
        else:
            self._start_game()

    def _start_game(self) -> None:
        self._set_menu(None)
        self._end_arrival()
        self._show_place(self.state.place.name)
        camera.fov = ZOOM_START
        self.hud = Hud()
        self.chat = Chat(on_send=self.network.send_say)
        self.daylight.set(self.state.quest.is_night)  # it came long ago

    def _leave_game(self, is_signed_in: bool = True) -> None:
        """The server no longer has our character: go back to the menu."""
        self.network.character_id = None
        self._forget_plans()
        self.skills_ready_at, self.wanted_skill = [0.0, 0.0, 0.0], None
        self.knew_wave = True
        self.entrance.stop()
        self.departure.stop(self.forest)
        self.homeward.stop(self.crete)
        self.way_out.stop()
        self.voyage.stop()
        self.doorway.stop()
        self.dive.stop()
        self.has_seen_clearing = False
        if self.heracles:
            self.heracles.stop_talking()
            self.heracles.times_chatted = 0
        if self.icarus:
            self.icarus.forget()
        if self.icarus_on_crete:
            self.icarus_on_crete.stop_talking()
            self.icarus_on_crete.times_chatted = 0
        for speaker in (self.theseus_on_crete, self.ariadne_on_crete):
            if speaker:
                speaker.stop_talking()
                speaker.times_chatted = 0
        if self.fly_over:
            self.fly_over.forget()
        if self.athenians_on_crete:
            self.athenians_on_crete.forget()
        if self.minos:
            self.minos.forget()
        if self.ariadne:
            self.ariadne.stop_talking()
            self.ariadne.times_chatted = 0
        if self.daedalus:
            self.daedalus.stop_talking()
            self.daedalus.times_chatted = 0
        if self.theseus:
            self.theseus.stop_talking()
            self.theseus.times_chatted = 0
        if self.poseidon:
            self.amphitrite.stop_talking()
            self.amphitrite.times_chatted = 0
            self.poseidon.forget()
            self.seabed.dolphins.forget()
        self._show_place("island")
        self.speaker.stop_talking()
        self.inscription.stop_talking()
        self.inscription = Inscription()
        self.collar.stop_talking()
        self.collar = Collar()
        self.closeness = 0.0
        self.attack.stop_talking()
        self.attack = CyclopsAttack()
        self.homecoming.stop_talking()
        self.homecoming.fight.remove()
        self.homecoming.gift.forget()
        self.homecoming = Homecoming(self.shake)
        self.state = GameState()
        self._match_characters_to_units()
        self.storm.stop()
        self.daylight.set(False)
        self.fireflies.refresh(0)
        self.butterflies.refresh(0)
        self.flood.stop()
        self.flood = Flood(self.island.sea, self.shake)
        self.drifts_at = self.wakes_since = None
        if self.ending:
            destroy_all(self.ending)
            self.ending = None
        self.campfire.relight()
        self._cover(self.aithra.character)
        self.waking = False
        sounds.stop()
        self.pointer.show(None)
        self.hover_marker.enabled = False
        if self.hud:
            destroy_all(self.hud)
            destroy_all(self.chat)
            self.hud = self.chat = None
        if is_signed_in:
            self._receive_characters(self.own_characters)

    # --- The game ---

    @property
    def people(self) -> dict[str, Character]:
        """Players and the cyclops."""
        return {i: character for i, character in self.characters.items() if isinstance(character, Character)}

    @property
    def is_talking(self) -> bool:
        return any(
            part.is_talking for part in (*self.speakers, self.attack, self.homecoming, self.inscription, self.collar, self.flood)
        )

    @property
    def is_helpless(self) -> bool:
        """The wave carries the player, or they are not awake after it, or they are on the way to another place."""
        return (
            self.flood.is_carrying or self.waking or self.voyage.is_under_way or self.doorway.is_under_way
            or self.departure.is_under_way or self.dive.is_under_way or self.way_out.is_under_way or self.homeward.is_under_way
        )

    def input(self, key: str) -> None:
        if self.arrival and self.arrival.is_playing:
            self.arrival.press(key)
        if not self.hud:
            return
        if self.chat.is_typing and "mouse" not in key and "scroll" not in key:
            self.chat.press(key)  # and nothing else: these are letters
            return
        if key == "m":
            sounds.switch()
            return
        if key == "h":
            self.hud.switch_help()
            return
        if self.speaker and self.speaker.is_talking:
            self.speaker.press(key)
            return
        if self.inscription.is_talking:
            self.inscription.window.press(key)
            return
        if self.collar.is_talking:
            self.collar.window.press(key)
            return
        if self.attack.is_talking:
            self.attack.press(key)
            return
        if self.homecoming.is_talking:
            self.homecoming.press(key)
            return
        if self.flood.is_talking:
            self.flood.press(key)
            return
        if self.is_helpless:
            return
        player = self.state.player
        if key == "enter":
            self.chat.open()
        elif key == "scroll up":
            camera.fov = clamp(camera.fov - 1, ZOOM_MIN, self._zoom_max)
        elif key == "scroll down":
            camera.fov = clamp(camera.fov + 1, ZOOM_MIN, self._zoom_max)
        elif key == "left mouse up":
            self.controls.release()
        elif key in KEYS and player and KEYS.index(key) in self.state.quest.known_skills:
            self.wanted_skill = KEYS.index(key), time.monotonic() + SKILL_WAITS
        elif key == "space" and player and self.shown_place in ("yard", "labyrinth"):
            self._leap(player)
        elif key == "f" and player and self._may_eat():
            self.network.send_eat()
        elif key == "e" and player and self.shown_place == "labyrinth" and self.asterius.may_call(player, self.state.quest, self.state.bull):
            self.network.send_name()
        elif key == "e" and player and self.departure.is_near(player, self.state.place, self.state.quest):
            self._forget_plans()
            self.departure.is_awaited = True
        elif key == "e" and player and self.homeward.is_near(player, self.state.place, self.state.quest):
            self._forget_plans()
            self.homeward.is_awaited = True
        elif key == "e" and player and self._is_near_companion(player):
            self._forget_plans()
            self.speaker.is_awaited = True
        elif key == "e" and player and self.voyage.is_near(player, self.state.place, self.state.quest):
            self._forget_plans()
            self.voyage.is_awaited = True
        elif key == "e" and player and self.doorway.is_near(player, self.state.place, self.state.quest):
            self._forget_plans()
            self.doorway.is_awaited = True
        elif key == "e" and player and self.dive.is_near(player, self.state.place, self.state.quest):
            self._forget_plans()
            self.dive.is_awaited = True
        elif key == "e" and player and self.speaker and self.speaker.is_near(player):
            self._forget_plans()
            self.speaker.is_awaited = True  # until the player stops
        elif key == "e" and player and self.is_in_forest and self.feather_work.feather_in_reach(player, self.state.quest) is not None:
            self._go_to_feather(self.feather_work.feather_in_reach(player, self.state.quest), player)
        elif key == "e" and player and self.is_in_forest and self.bee_work.is_near(player, self.state.quest):
            self._go_to_wax(player)
        elif key == "e" and not self.is_on_island:
            pass  # nothing else to do in the other places yet
        elif key == "e" and player and self._may_take_pitchfork() and self.pitchfork.is_near(player):
            self._forget_plans()
            self.pitchfork.is_awaited = True
        elif key == "e" and player and self.garden_work.vegetable_in_reach(player, self.state.quest) is not None:
            self._go_to_vegetable(self.garden_work.vegetable_in_reach(player, self.state.quest), player)
        elif key == "e" and player and self._may_blow() and self.seashell.is_near(player):
            self._go_to_shell(player)
        elif key == "e" and player and self.state.quest.can_heave and self.stone.is_near(player):
            self._go_to_stone(player)
        elif key == "e" and player:
            self._forget_plans()
            self.hay.chosen = self.hay.pile_in_reach(player, self.state.quest)
        elif key == "left mouse down" and player and not self.chat.is_under_mouse and self._hovered_enemy():
            enemy = self._hovered_enemy()
            self._forget_plans()
            self.controls.press_enemy(enemy.unit)
        elif key == "left mouse down" and player and not self.chat.is_under_mouse and self._is_over_boat():
            self._forget_plans()
            quest = self.state.quest
            (self.departure if quest.can_depart else self.homeward if quest.can_go_home else self.voyage).is_awaited = True
            self.controls.go_to(self.voyage.tile_of(self.state.place), player)
        elif key == "left mouse down" and player and not self.chat.is_under_mouse and self._door_under_mouse():
            self._forget_plans()
            self.doorway.is_awaited = True
            self.controls.go_to(self._door_under_mouse().tile, player)
        elif key == "left mouse down" and player and not self.chat.is_under_mouse and self._is_over_deep():
            self._forget_plans()
            self.dive.is_awaited = True
            self.controls.go_to(self.dive.tile_of(self.state.place), player)
        elif key == "left mouse down" and player and not self.chat.is_under_mouse and self._speaker_under_mouse():
            self._forget_plans()
            speaker = self._speaker_under_mouse()
            speaker.is_awaited = True
            self.controls.go_to(speaker.unit.tile, player)
        elif key == "left mouse down" and player and not self.chat.is_under_mouse and self.is_in_forest:
            feather = self.feather_work.feather_at(self._hovered_tile(), self.state.quest)
            if feather is not None:
                self._go_to_feather(feather, player)
            elif self.bee_work.is_at(self._hovered_tile(), self.state.quest):
                self._go_to_wax(player)
            else:
                self._forget_plans()
                self.controls.press(self._hovered_tile(), player)
        elif key == "left mouse down" and player and not self.chat.is_under_mouse and not self.is_on_island:
            self._forget_plans()
            self.controls.press(self._hovered_tile(), player)
        elif key == "left mouse down" and player and not self.chat.is_under_mouse:
            pile = self.hay.pile_at(self._hovered_tile(), self.state.quest)
            vegetable = self.garden_work.vegetable_at(self._hovered_tile(), self.state.quest)
            self._forget_plans()
            if self._may_take_pitchfork() and self._is_near_mouse(
                self.pitchfork.position, self.pitchfork.HEIGHT
            ):
                self.pitchfork.is_awaited = True
                self.controls.go_to(PITCHFORK_TILE, player)
            elif self._may_blow() and self._is_near_mouse(self.seashell.position, self.seashell.HEIGHT):
                self._go_to_shell(player)
            elif self.state.quest.can_heave and self._is_near_mouse(
                self.stone.place, self.stone.HEIGHT, self.stone.HALF_WIDTH
            ):
                self._go_to_stone(player)
            elif vegetable is not None:
                self._go_to_vegetable(vegetable, player)
            elif pile is not None:
                self.hay.chosen = pile
                self.controls.go_to(HAY_TILES[pile], player)
            else:
                self.controls.press(self._hovered_tile(), player)

    def _go_to_vegetable(self, vegetable: int, player: Unit) -> None:
        self._forget_plans()
        self.garden_work.chosen = vegetable
        self.controls.go_to(picking_place(vegetable), player)

    def _go_to_feather(self, feather: int, player: Unit) -> None:
        self._forget_plans()
        self.feather_work.chosen = feather
        self.controls.go_to(FEATHERS[feather], player)

    def _go_to_wax(self, player: Unit) -> None:
        self._forget_plans()
        self.bee_work.is_awaited = True
        self.controls.go_to(WAX_TILE, player)

    def _go_to_shell(self, player: Unit) -> None:
        self._forget_plans()
        self.seashell.is_awaited = True
        self.controls.go_to(self.seashell.nearest_place(player), player)

    def _go_to_stone(self, player: Unit) -> None:
        self._forget_plans()
        self.stone.is_awaited = True
        self.controls.go_to(HEAVE_TILE, player)

    def _forget_plans(self) -> None:
        """The player decided to do something else."""
        self.controls.reset()
        self.voyage.is_awaited = self.doorway.is_awaited = self.dive.is_awaited = self.departure.is_awaited = self.homeward.is_awaited = False
        self.aithra.is_awaited = False
        if self.heracles:
            self.heracles.is_awaited = False
        if self.icarus:
            self.icarus.is_awaited = False
            self.feather_work.chosen = None
            self.bee_work.is_awaited = False
        if self.icarus_on_crete:
            self.icarus_on_crete.is_awaited = False
        if self.ariadne_on_crete:
            self.theseus_on_crete.is_awaited = self.ariadne_on_crete.is_awaited = False
        if self.minos:
            self.minos.is_awaited = False
        if self.ariadne:
            self.ariadne.is_awaited = False
        if self.daedalus:
            self.daedalus.is_awaited = False
        if self.theseus:
            self.theseus.is_awaited = False
        if self.poseidon:
            self.amphitrite.is_awaited = self.poseidon.is_awaited = False
        self.pitchfork.is_awaited = False
        self.seashell.is_awaited = False
        self.stone.is_awaited = False
        self.garden_work.chosen = None
        self.hay.chosen = None

    def update(self) -> None:
        for message in self.network.poll():
            self._receive(message)
        self.entrance.refresh()
        if self.arrival:
            self.arrival.refresh()
            self._sound_world()
        if not self.hud:
            return
        self._show_place(self.state.place.name)
        for unit in self.state.units.values():
            unit.update(time.dt)
        player = self.state.player
        if player:
            self._control_player(player)

        self._match_characters_to_units()
        self.doorway.is_shut = self.state.is_door_shut
        for passage in (self.voyage, self.doorway, self.dive, self.way_out):
            passage.refresh(player, self.state.place, self.state.quest)
        if self.is_on_island:
            self._cover(self.aithra.character)
        if self.is_on_crete:
            self._refresh_crete(player)
        self._wake_on_island()
        if self.is_in_forest:
            self.departure.refresh(player, self.state.place, self.state.quest, self.forest)
            self.icarus.sit_in_boat(self.departure.is_sailing)
        if self.shown_place in ("throne", "seabed"):  # the ring goes from hand to hand there
            (self.minos if self.shown_place == "throne" else self.amphitrite).hero = self.characters.get(self.state.client_id)
        if self.shown_place == "yard":
            self.ariadne.hero = self.characters.get(self.state.client_id)
            self.bull_lesson.refresh(player, self.state.quest)
        self.bull_lesson.show_sign(player, self.state.quest, self.state.bull if self.shown_place in ("yard", "labyrinth") else None)
        if self.shown_place == "labyrinth" and player:
            self.bull_lesson.refresh(player, self.state.quest)
            figure = next((c for c in self.characters.values() if isinstance(c, Minotaur)), None)
            self.asterius.refresh(self.state, figure, self.labyrinth, self.daylight, self.thread_way, player)
        for speaker in {"island": (self.aithra,), "forest": (self.heracles, self.icarus), "crete": (self.icarus_on_crete, self.theseus_on_crete, self.ariadne_on_crete), "throne": (self.minos,), "yard": (self.ariadne, self.daedalus), "labyrinth": (self.theseus,), "seabed": (self.amphitrite, self.poseidon)}.get(self.shown_place, ()):
            speaker.refresh(player, self.state.quest, self.state.is_hunted)
        self.attack.refresh(self.state, is_busy=self.is_talking)
        self.inscription.refresh(player, is_busy=self.is_talking)
        self.collar.refresh(self.state, is_busy=self.is_talking)
        self.flood.refresh(self.state, is_dark=self.daylight.night == 1, is_busy=self.is_talking)
        self._end_chapter()
        if self.shown_place == "cave":
            giant = next((c for c in self.people.values() if c.unit.kind == "polyphemus"), None)
            self.homecoming.refresh(self.state, self.cave, giant, self.people.get(self.state.client_id), is_busy=self.is_talking and not self.homecoming.is_talking)
            if self.homecoming.has_heard and self.network.send_heard():
                self.homecoming.has_heard = False
        hovered_enemy = self._hovered_enemy()
        middle, seen_from = camera.position + camera.forward * CAMERA_DISTANCE, camera.fov * SEEN_FROM[0] + SEEN_FROM[1]
        for character in self.characters.values():
            # Whoever is outside the picture would still take time, because the sun sees the whole map.
            set_shown(character, abs(character.x - middle.x) + abs(character.z - middle.z) < seen_from)
            character.is_highlighted = character is hovered_enemy
            is_close = self.closeness > 0 and self.special_view < self.usual_view
            character.has_no_signs = is_close or self.homecoming.is_talking  # a name would hide the face of the giant
            self._cover(character)
            self._carry(character)
            if self.shown_place == "labyrinth":
                self._give_torch(character)
            if character.unit is player:
                character.has_fleece = self._has_fleece()
            if isinstance(character, Wolf):
                character.watch(self.state.units)
            character.refresh()
        if self.is_on_island:
            self._refresh_island(player)
        elif player and not self.is_in_forest:
            place = {"cave": self.cave, "crete": self.crete, "throne": self.throne_hall, "yard": self.bull_yard, "labyrinth": self.labyrinth, "seabed": self.seabed}[self.shown_place]
            place.open_up(to_3d(*player.position, height=0.9))
            if self.shown_place == "throne":
                self.throne_hall.open_yard(self.state.quest.can_enter_yard)
            if self.shown_place == "yard":
                self.bull_yard.labyrinth_door.show_open(self.state.quest.has_met_daedalus)
            if self.shown_place == "labyrinth":
                self._light_labyrinth(player)
                self.athenians.refresh(self.state.quest, middle)
            if self.is_on_crete:
                self.homeward.seat(self.crete, self.characters.get(self.state.client_id))
            if self.shown_place == "seabed":
                self.seabed.dolphins.refresh(player.position, AMPHITRITE_TILE if self.state.quest.ring == "none" else None)
        elif player:
            self.forest.door_stone.show_open(self.state.quest.can_enter_cave)
            self.feather_work.refresh(self.state.quest, self.characters.get(self.state.client_id))
            self.bee_work.refresh(self.state, camera.position + camera.forward * CAMERA_DISTANCE)
            self.departure.seat(self.forest, self.characters.get(self.state.client_id), self.icarus.character)
            seen_place = self.icarus.flight.seen_place or self.departure.seen_place(self.forest)
            self.forest.open_up(seen_place or to_3d(*player.position, height=0.9))
            self.has_seen_clearing |= distance(player.position, CLEARING) < CLEARING_SEEN_FROM
        if not self.stone.is_being_lifted and not self.collar.is_waiting:
            self.shown_quest = self.state.quest
        if player:
            self._show_xp(player)
            self._follow(player)
        self._show_effects()
        self._breathe()
        self._sound_world()
        self.daylight.refresh(self.state.quest.is_night, self.homecoming.dusk, self.homecoming.closed)

        speaker_under_mouse = self._speaker_under_mouse()
        for speaker in self.speakers:
            speaker.character.is_friend = True
            speaker.character.is_highlighted = speaker is speaker_under_mouse and not self.is_talking
        nothing_to_mark = hovered_enemy or speaker_under_mouse or self.is_talking or self.is_helpless
        hovered = None if nothing_to_mark else self._hovered_tile()
        self.hover_marker.enabled = hovered is not None
        if hovered:
            self.hover_marker.position = to_3d(*hovered, height=0.02)
            self.hover_marker.rotation_x = 90 - slope_at(hovered[0] + 0.5, hovered[1] + 0.5)
        sees_sky = self.asterius.sky.enabled
        self.pointer.show(None if sees_sky else self._task_place())
        if self.hud.aspect_ratio != window.aspect_ratio:  # the window has another shape now
            help_left = self.hud.help_left
            destroy_all(self.hud)
            self.hud = Hud(help_left)
        self.hud.show(self.network.is_connected, self.state, self.shown_quest, self._hint(), self.is_talking)
        self.hud.skills.show(player.weapon if player else None, self.state.quest.known_skills, self._skill_wait)
        if not self.is_talking:
            if self.state.quest.knows_wave and not self.knew_wave:
                self.hud.announce(f"Nauja galia: {WAVE.name}\nSpausk {KEYS[WAVE_SLOT].upper()}")
            self.knew_wave = self.state.quest.knows_wave
            if self.bull_lesson.has_just_learned:
                self.bull_lesson.has_just_learned = False
                self.hud.announce("Šuolis per jautį\nišmoktas")
        set_enabled(self.hud, not self.is_helpless and not sees_sky)
        if self.is_talking or self.is_helpless:
            self.chat.close(keeps_draft=True)
        set_enabled(self.chat, not self.is_helpless and not sees_sky)
        self.chat.refresh(self.state.chat, self.is_talking)

    def _has_fleece(self) -> bool:
        """Behind the belt. In the boat it is the sail."""
        if self.shown_place == "cave":
            return self.homecoming.gift.is_taken
        return self.state.quest.has_fleece and not self.departure.is_sailing

    def _refresh_crete(self, player: Unit | None) -> None:
        quest = self.state.quest
        self.homeward.refresh(player, self.state.place, quest, self.crete)
        self.daylight.lift_mist(max(self.homeward.clears_air, 0.6 * self.fly_over.clears_air))
        is_busy = self.is_talking or self.is_helpless
        self.athenians_on_crete.refresh(quest, camera.position + camera.forward * CAMERA_DISTANCE, is_quiet=is_busy)
        if player:
            self.fly_over.refresh(quest, player.tile[1], may_begin=not is_busy)

    def _wake_on_island(self) -> None:
        """The sea has brought the player home. It is still dark."""
        if self.homeward.wakes_ashore and self.is_on_island:
            self.homeward.wakes_ashore = False
            self.waking, self.wakes_since = True, None
            self.glance = self.closeness = 0.0
            camera.fov = min(self.usual_view, self._zoom_max)
        if self.waking and self.wakes_since is None and self.is_on_island and not self.homeward.is_under_way:
            self.wakes_since = time.monotonic()

    def _is_near_companion(self, player: Unit) -> bool:
        """Icarus has something to say, and that is more important than the boat beside him."""
        if self.is_on_crete:
            return self.state.quest.crete == "landed" and self.icarus_on_crete.is_near(player)
        return self.is_in_forest and self.state.quest.seeks_companion and self.icarus.is_near(player)

    def _refresh_island(self, player: Unit | None) -> None:
        """What is only there."""
        quest, position = self.state.quest, player.position if player else None
        self.boat.refresh(self.island.sea.height_at(self.boat.x, self.boat.z))
        self.campfire.refresh(self.island.sea.height_at(self.campfire.x, self.campfire.z))
        self.pitchfork.refresh(quest)
        self.hay.refresh(quest)
        self.seashell.refresh(self.people.values())
        self.stone.refresh(self.people.values(), position or HEAVE_TILE)
        self.garden_work.refresh(quest, self.characters.get(self.state.client_id))
        calm = (1 - self.storm.strength) * (1 - self.flood.hush)
        self.fireflies.refresh(self.daylight.lamps * calm)
        self.butterflies.refresh((1 - self.daylight.lamps) * calm)
        self.tree.refresh(position)
        self.house.refresh(position, self.daylight.lamps * self.campfire.burning)

    # --- The end of the chapter ---

    def _cover(self, character: Character | Beast) -> None:
        """The second wave hides everybody else: only this player sees it, and the others are not really in it."""
        is_covered = character.unit is not self.state.player and self.flood.has_covered(character.position)
        set_enabled(character, not is_covered)
        if character is self.aithra.character:
            character.has_no_signs = is_covered
        elif is_covered or self.is_helpless:
            character.has_no_signs = True

    def _breathe(self) -> None:
        """Everybody who stands on the sea bottom makes bubbles."""
        here = {i: c for i, c in self.people.items() if c.unit.is_alive} if self.shown_place == "seabed" else {}
        for gone in self.breaths.keys() - here.keys():
            destroy_all(self.breaths.pop(gone).bubbles)
        for unit_id, character in here.items():
            if unit_id not in self.breaths:
                self.breaths[unit_id] = Breath(self, len(self.breaths))
            mouth = character.position + Vec3(0, character.height * 0.90, 0) + Vec3(*scene.getRelativeVector(character, (0, 0, 0.16)))
            self.breaths[unit_id].refresh(mouth)

    def _give_torch(self, character: Character | Beast) -> None:
        if isinstance(character, Character):
            character.take_torch()
            character.torch.burning = self.asterius.burning

    def _light_labyrinth(self, player: Unit) -> None:
        """The torch of the player shines, and so does the nearest one of the others."""
        own = self.characters.get(self.state.client_id)
        own.torch.light_up(own.position)
        others = [c for c in self.people.values() if c is not own and c.torch and distance(c.unit.position, player.position) < OTHER_TORCH_SEEN]
        nearest = min(others, key=lambda c: distance(c.unit.position, player.position), default=None)
        self.daylight.light_other_torch(nearest.torch.place if nearest else None, self.asterius.burning)
        self.thread_way.follow(own)
        self.state.has_seen_depth |= is_deep(player.tile)

    def _carry(self, character: Character | Beast) -> None:
        """What the water does with the player, and how they wake up on the shore after it."""
        if character.unit is not self.state.player or not isinstance(character, Character):
            return
        self.dive.move(character)
        castaway = character.castaway
        if self.flood.is_carrying:
            if self.flood.carried_for:
                castaway.drift, castaway.swept_for = self.flood.drifted(character.unit), self.flood.carried_for
        elif self.waking:
            seconds = 0.0 if self.wakes_since is None else time.monotonic() - self.wakes_since
            is_hurt = character.unit.hp < character.unit.stats.max_hp  # somebody attacks: no time to lie
            self.waking = seconds < WAKES_UP_IN and not is_hurt
            castaway.wake_time = seconds
            if is_hurt:
                castaway.rescue()
        elif castaway.is_helpless:
            castaway.rescue()

    def _end_chapter(self) -> None:
        """The wave has taken the player: it gets dark, and the server moves them to the forest."""
        if self.flood.is_over and not self.ending:
            line, second_line = CHAPTER_ENDS
            self.ending = Curtain(
                line, second_line=second_line, fade_time=ENDING_FADE, dark_time=ENDING_DARK,
                when_dark=lambda: setattr(self, "drifts_at", 0.0), when_opens=self._open_eyes,
            )
        if self.drifts_at is not None and self.state.quest.is_night and time.monotonic() >= self.drifts_at and self._prepare_place("forest"):
            self.network.send_drift()
            self.drifts_at = time.monotonic() + DRIFT_AGAIN_AFTER
        if self.drifts_at is not None and not self.state.quest.is_night:
            self._reach_shore()

    def _reach_shore(self) -> None:
        """Still in the dark: when it opens, it is a morning on the shore of the forest."""
        self.drifts_at = None
        self.flood.stop()
        self.waking = True
        self.aithra.times_chatted = 0
        self.glance = self.closeness = 0.0
        camera.fov = min(self.usual_view, self._zoom_max)

    def _open_eyes(self) -> None:
        self.ending = self.drifts_at = None
        self.wakes_since = time.monotonic()
        self.flood.stop()  # if the server has not answered, the night goes on and the wave will come again

    def _hint(self) -> str:
        """What the player can do right here."""
        player, quest = self.state.player, self.state.quest
        if not player or not player.is_alive or self.is_talking or self.is_helpless:
            return ""
        if self.state.is_chased_by_bees and time.monotonic() >= self.stands_until:
            return "Bėk prie upelio!"
        if self.departure.is_near(player, self.state.place, quest):
            return "E: plaukti į Kretą"
        if self.homeward.is_near(player, self.state.place, quest):
            return "E: plaukti namo"
        if self.voyage.is_near(player, self.state.place, quest) and not self.state.foe and not self._is_near_companion(player):
            return self.voyage.hint(player, self.state.place, quest)
        if self.doorway.is_near(player, self.state.place, quest) and not self.state.foe:
            return self.doorway.hint(player, self.state.place, quest)
        if self.dive.is_near(player, self.state.place, quest):
            return self.dive.hint(player, self.state.place, quest)
        if player.is_armed and (hint := self._beast_hint(player)):
            return hint
        if self.shown_place in ("yard", "labyrinth") and (hint := self.bull_lesson.hint(player, quest, self.state.bull)):
            return hint
        if self.shown_place == "labyrinth" and (hint := self.asterius.hint(player, quest, self.state.bull)):
            return hint
        if self.shown_place in ("crete", "throne", "yard", "labyrinth", "seabed"):
            return f"E: kalbėtis su {self.speaker.name_for(quest)}" if self.speaker and self.speaker.is_near(player) else ""
        if self.shown_place == "cave":
            if self.homecoming.fight.threatens(player):
                return "Bėk nuo raudonos žemės!"
            return "Tarpas: pulti" if self._enemies_in_reach(player) else ""
        if self.is_in_forest:
            if quest.lesson == "practice" and not quest.is_drilled and distance(player.tile, POST_TILE) <= POST_SEEN_FROM:
                return "     ".join(f"{k.upper()}: {skill.name.lower()}" for k, skill in zip(KEYS, SKILLS[player.weapon]))
            if self.speaker.is_near(player):
                return f"E: kalbėtis su {self.speaker.name_for(quest)}"
            if self.feather_work.chosen is not None or self.bee_work.is_awaited or time.monotonic() < self.hands_free_at:
                return ""
            if self.bee_work.is_near(player, quest):
                return "E: paimti vaško"
            return "E: paimti plunksną" if self.feather_work.feather_in_reach(player, quest) is not None else ""
        if self.state.foe and player.is_armed:
            near = self._enemies_in_reach(player)
            if any(
                character.is_slamming and distance(player.tile, character.unit.tile) <= SLAM_REACH
                for character in self.people.values()
            ):
                return "Bėk iš rato!"
            if any(i in near and character.is_swinging for i, character in self.people.items()):
                return "Atsitrauk!"
            if near:
                return "Tarpas: pulti"
        if self.aithra.is_near(player):
            return f"E: kalbėtis su {self.aithra.name_for(quest)}"
        if self.pitchfork.is_near(player):
            if quest.stage == "new":
                return "Pirma pasikalbėk su Aitra"
            if quest.stage == "fetching":
                return "E: paimti šakes"
        if self.seashell.is_near(player) and quest.can_call_cyclops and time.monotonic() >= self.hands_free_at:
            return "E: pūsti į kriauklę" if self._may_blow() else "Palauk, kol jūra nurims"
        if self.stone.is_near(player) and quest.can_heave:
            if self.stone.was_too_heavy:
                return f"Per sunkus. Reikia {LIFT_LEVEL} lygio" if quest.stage == "growing" else "Per sunkus. Nė nekrusteli"
            if time.monotonic() >= self.hands_free_at:
                return "E: kelti akmenį"
        works = self.garden_work.chosen is not None or time.monotonic() < self.hands_free_at
        if not works and self.garden_work.vegetable_in_reach(player, quest) is not None:
            return "E: rauti daržovę"
        if self.hay.chosen is None and self.hay.pile_in_reach(player, quest) is not None:
            return "E: grėbti šieną"
        return ""

    def _beast_hint(self, player: Unit) -> str:
        beasts = [beast for beast in self.characters.values() if isinstance(beast, Beast) and beast.unit.is_alive]
        if any(beast.unit.threatens(player.tile) for beast in beasts):
            return "Žingtelėk į šoną!"
        if any(beast.is_slamming and distance(player.tile, beast.unit.tile) <= SLAM_REACH for beast in beasts):
            return "Bėk iš rato!"
        near = [beast for beast in beasts if in_reach(player.stats, player.tile, beast.unit.tile)]
        if any(beast.is_dizzy for beast in near):
            return "Apsvaigo. Pulk!" if self.is_on_island else "Prašovė. Pulk!"
        return "Tarpas: pulti" if near else ""

    def _task_place(self) -> Vec3 | None:
        """Where the player has to go now: a point above that place."""
        player, quest = self.state.player, self.state.quest
        if not player or not player.is_alive or self.is_talking or self.stone.is_being_lifted or self.collar.is_waiting:
            return None
        if self.is_helpless:
            return None
        if quest.has_met_theseus and self.shown_place in CRETAN_PLACES:
            return self._place_after_theseus(player, quest)
        if self.is_on_crete:
            if quest.crete == "landed":
                return None if self.icarus_on_crete.is_near(player) else to_3d(*place_of("icarus", quest), height=2.4)
            if quest.has_met_minos and not quest.has_met_poseidon:
                return None if self.dive.is_near(player, self.state.place, quest) else to_3d(*DIVE_TILE, height=1.5)
            return None if self.doorway.is_near(player, self.state.place, quest) else to_3d(*PALACE_DOOR, height=2.7)
        if self.shown_place == "throne":
            if quest.can_enter_yard:
                return None if self.doorway.is_near(player, self.state.place, quest) else to_3d(*YARD_WAY, height=1.9)
            if quest.has_met_minos and not quest.brings_ring:
                return None if self.doorway.is_near(player, self.state.place, quest) else to_3d(*HALL_DOOR, height=1.9)
            return None if self.minos.is_near(player) else to_3d(*place_of("minos", quest), height=2.4)
        if self.shown_place == "yard" and quest.learns_leap:
            return self.bull_lesson.place(player)
        if self.shown_place == "yard" and quest.has_thread:
            is_there = self.doorway.is_near(player, self.state.place, quest) if quest.has_met_daedalus else self.daedalus.is_near(player)
            return None if is_there else to_3d(LABYRINTH_DOOR[0] + 1.1, LABYRINTH_DOOR[1], height=3.2)
        if self.shown_place == "yard":
            is_awaited = not quest.has_met_ariadne or quest.awaits_thread
            return None if not is_awaited or self.ariadne.is_near(player) else to_3d(*place_of("ariadne", quest), height=2.4)
        if self.shown_place == "seabed":
            if quest.has_met_poseidon:
                return None if self.dive.is_near(player, self.state.place, quest) else to_3d(*RISE_TILE, height=1.5)
            waits = self.poseidon if quest.awaits_poseidon else self.amphitrite
            return None if waits.is_near(player) else to_3d(*waits.unit.tile, height=2.6)
        if not self.is_on_island and not self.is_in_forest:
            return None
        if self.is_in_forest:
            if quest.has_departed:
                near = self.voyage.is_near(player, self.state.place, quest)
                return None if near else to_3d(*self.departure.tile(), height=1.5)
            if quest.can_depart:
                near = self.departure.is_near(player, self.state.place, quest)
                return None if near else to_3d(*self.departure.tile(), height=1.5)
            if quest.seeks_companion:
                return None if self.icarus.is_near(player) else to_3d(*place_of("icarus", quest), height=2.4)
            if quest.seeks_cave or quest.left_cave_early:
                return None if self.doorway.is_near(player, self.state.place, quest) else to_3d(*CAVE_DOOR, height=1.9)
            if not self.has_seen_clearing and not quest.knows_third_path:
                return to_3d(CLEARING[0] - 0.5, CLEARING[1] - 0.5, height=1.5)
            if quest.seeks_icarus:
                place = ICARUS_TILE if self.icarus.has_landed else PATHS[2][2]
                return None if self.icarus.is_near(player) else to_3d(*place, height=1.6)
            character = self.heracles.character
            if quest.lesson == "practice" and not quest.is_drilled:
                return self.post.position + Vec3(0, 2.3, 0)
            if quest.wolf_hunt == "hunting":
                wolf = min(self.state.living_wolves, key=lambda u: distance(u.tile, player.tile), default=None)
                if not wolf or distance(wolf.tile, player.tile) < SEES_ENEMY_AT:
                    return None
                return to_3d(*wolf.position, height=1.9)
            if quest.lycaon == "met" or quest.awaits_lycaon and quest.wolf_hunt == "told":
                lycaon = self.state.lycaon
                goal = lycaon.position if lycaon else WOLF_DEN
                return None if distance(goal, player.position) < SEES_ENEMY_AT else to_3d(*goal, height=2.4)
            if quest.gathers_feathers:
                if self.feather_work.is_ready_to_gather(player) or time.monotonic() < self.hands_free_at:
                    return None
                return self.feather_work.place_of(self.feather_work.nearest(player, quest)) + Vec3(0, 0.8, 0)
            if self.state.is_chased_by_bees:
                return to_3d(*self.bee_work.nearest_bank(player), height=1.2)
            if quest.seeks_wax:
                is_taking = self.bee_work.is_ready_to_take(player) or time.monotonic() < self.hands_free_at
                return None if is_taking else to_3d(*WAX_TILE, height=2.3)
            if self.icarus.flight.is_on:
                return None
            if quest.has_all_feathers or quest.brings_wax or quest.icarus in ("ready", "flown"):
                return to_3d(*place_of("icarus", quest), height=1.9)
            return None if quest.has_met_icarus else character.position + Vec3(0, character.height + 0.5, 0)
        if self.state.is_hunted:
            character = next((c for c in self.characters.values() if c.unit is self.state.boss), None)
            if not character or distance(player.tile, character.unit.tile) < SEES_ENEMY_AT:
                return None
            return character.position + Vec3(0, character.height + 0.9, 0)
        if quest.awaits_cyclops:
            return None
        if quest.asterius == "sailed":
            return None
        if quest.can_sail:
            if self.voyage.is_near(player, self.state.place, quest):
                return None
            return to_3d(*self.voyage.tile_of(self.state.place), height=1.5)
        if quest.stage == "told" or quest.can_lift(player.level):
            return self.stone.place + Vec3(0, self.stone.HEIGHT + 0.7, 0)
        if self.collar.leader and self._beaten_leader():  # he fell, but the player was not near
            return self._beaten_leader().position + Vec3(0, 2, 0)
        if quest.awaits_leader:
            leader = self.state.boar_leader
            if not leader or distance(leader.tile, player.tile) < SEES_ENEMY_AT:
                return None
            return to_3d(*leader.position, height=2.6)
        if quest.stage == "growing":
            boar = min(self.state.living_boars, key=lambda u: distance(u.tile, player.tile), default=None)
            if not boar or distance(boar.tile, player.tile) < SEES_ENEMY_AT:
                return None
            return to_3d(*boar.position, height=1.9)
        if self.hay.is_ready_to_rake(player) or self.garden_work.is_ready_to_pick(player):
            return None  # already working
        if quest.stage in ("new", "picked", "raked", "won", "tried", "lifted", "proved"):
            return to_3d(*AITHRA_TILE, height=2.5)
        if quest.stage == "picking":
            chosen = self.garden_work.chosen
            return self.garden_work.top_of(self.garden_work.nearest(player, quest) if chosen is None else chosen)
        if quest.stage == "fetching":
            return self.pitchfork.position + Vec3(0.1, 2.1, 0)
        pile = self.hay.chosen if self.hay.chosen is not None else self.hay.nearest(player, quest)
        return None if pile is None else to_3d(*HAY_TILES[pile], height=1.1)

    def _place_after_theseus(self, player: Unit, quest: Quest) -> Vec3 | None:
        """The same for the end of the third chapter."""
        def above(speaker: Speaker) -> Vec3 | None:
            return None if speaker.is_near(player) else to_3d(*speaker.unit.tile, height=2.4)

        def at_door(tile: Tile, height: float) -> Vec3 | None:
            return None if self.doorway.is_near(player, self.state.place, quest) else to_3d(*tile, height=height)

        if quest.asterius == "sailed":
            return None
        if self.shown_place == "labyrinth":
            if quest.is_free:
                return at_door(WAY_OUT, 2.4)
            return above(self.theseus) if quest.leads_out else None  # he is found by his steps
        goes_out = quest.is_free and quest.asterius != "told"
        if self.shown_place == "yard":
            return at_door(YARD_DOOR, 2.4) if quest.is_free else to_3d(LABYRINTH_DOOR[0] + 1.1, LABYRINTH_DOOR[1], height=3.2)
        if self.shown_place == "throne":
            if quest.asterius == "told":
                return above(self.minos)
            return at_door(HALL_DOOR, 1.9) if goes_out else at_door(YARD_WAY, 1.9)
        if self.shown_place == "seabed":
            return None if self.dive.is_near(player, self.state.place, quest) else to_3d(*RISE_TILE, height=1.5)
        if quest.asterius in ("led", "asked"):
            return above(self.theseus_on_crete)
        if quest.asterius == "cheered":
            return above(self.ariadne_on_crete)
        if quest.asterius == "parted":
            near = self.homeward.is_near(player, self.state.place, quest)
            return None if near else to_3d(*self.voyage.tile_of(self.state.place), height=1.5)
        return at_door(PALACE_DOOR, 2.7)

    # --- Controlling the local player ---

    def _control_player(self, player: Unit) -> None:
        if not self.network.is_connected or not player.is_alive or self.is_talking or self.is_helpless:
            self._forget_plans()
            self.wanted_skill = None
            return
        if self._held_direction() != (0, 0):
            self._forget_plans()
        if self.pitchfork.is_ready_to_take(player) and self.network.send_take():
            self.pitchfork.is_awaited = False
        if self.pitchfork.is_being_taken or player.is_leaping or player.is_down:
            return

        now = time.monotonic()
        if now < self.stands_until:
            return
        if self._wants_skill(now):
            if not player.is_moving:  # otherwise finish the current step first
                self._use_skill(player, self.wanted_skill[0])
            return
        target_id = self._find_target(player)
        if target_id and now >= self.hands_free_at:
            if not player.is_moving:  # otherwise finish the current step first
                self._attack(player, target_id)
            return

        if self.seashell.is_ready_to_blow(player):
            if now >= self.hands_free_at:
                self._blow(player)
            return

        if self.stone.is_ready_to_lift(player):
            if now >= self.hands_free_at:
                self._heave(player)
            return

        if self.garden_work.is_ready_to_pick(player):
            if now >= self.hands_free_at and not player.is_moving:
                self._pick(player, self.garden_work.chosen)
            return

        if self.is_in_forest and self.feather_work.is_ready_to_gather(player):
            if now >= self.hands_free_at and not player.is_moving:
                self._gather(player, self.feather_work.chosen)
            return

        if self.is_in_forest and self.bee_work.is_ready_to_take(player):
            if now >= self.hands_free_at and not player.is_moving:
                self._take_wax(player)
            return

        if self.hay.is_ready_to_rake(player):
            if now >= self.hands_free_at and not player.is_moving:
                self._rake(player, self.hay.chosen)
            return

        self.controls.blocked = self.state.blocked
        direction = self.controls.next_step(player, self._held_direction(), self._hovered_tile())
        if not direction or not neighbor(player.tile, direction, self.controls.blocked):
            return
        if self.network.send_move(direction):
            self.state.predict_move(direction)

    def _find_target(self, player: Unit) -> str | None:
        """The enemy to attack now: the clicked one, or the nearest while space is held."""
        if not player.is_armed:
            return None
        near = self._enemies_in_reach(player)
        if held_keys["space"] and not self.chat.is_typing:
            return min(near, key=lambda i: distance(player.tile, near[i].tile), default=None)
        if self._held_direction() != (0, 0):
            return None  # walking away
        return next((i for i, enemy in near.items() if enemy is self.controls.target), None)

    def _enemies_in_reach(self, player: Unit) -> dict[str, Unit]:
        return {
            i: enemy for i, enemy in self.state.living_enemies.items()
            if in_reach(player.stats, player.tile, enemy.tile)
        }

    def _attack(self, player: Unit, target_id: str) -> None:
        if self.network.send_attack(target_id):
            after_blow = AFTER_BLOW.get(player.weapon)
            standstill = player.stats.strike_delay + after_blow if after_blow else ATTACK_STANDSTILL
            self._keep_hands_busy(player.stats.attack_pause, standstill)
            player.attack(self.state.units[target_id])

    def _leap(self, player: Unit) -> None:
        """The server says if this was the right moment."""
        bull = self.state.bull
        if not player.is_alive or player.is_leaping or player.is_down or not bull or not bull.line or not self.state.quest.has_met_ariadne:
            return
        if self.network.send_leap():
            self._forget_plans()
            self.stands_until = time.monotonic() + LEAP_WAITS

    def _wants_skill(self, now: float) -> bool:
        """The key was pressed a moment ago, and the blow is possible now."""
        if self.wanted_skill and now > self.wanted_skill[1]:
            self.wanted_skill = None
        return self.wanted_skill is not None and now >= max(self.hands_free_at, self.skills_ready_at[self.wanted_skill[0]])

    def _use_skill(self, player: Unit, slot: int) -> None:
        self.wanted_skill = None
        skill = skill_of(player.weapon, slot)
        way = self._skill_way(player, skill) if skill else (0, 0)
        if not skill or not self.network.send_skill(slot, way):
            return
        self._keep_hands_busy(skill.time, standstill=skill.time)
        self.skills_ready_at[slot] = time.monotonic() + skill.pause
        player.use_skill(slot, way)

    def _skill_way(self, player: Unit, skill: Skill) -> tuple[float, float]:
        """Toward the enemy under the mouse, or the clicked one, or the nearest one; without enemies toward the mouse."""
        near = [
            enemy for enemy in self.state.living_enemies.values()
            if enemy.tile != player.tile and distance(player.tile, enemy.tile) <= skill.reach + skill.ahead + AIMS_FARTHER
        ]
        hovered = self._hovered_enemy()
        chosen = [enemy for enemy in near if enemy is self.controls.target or (hovered and enemy is hovered.unit)]
        enemy = min(chosen or near, key=lambda unit: distance(player.tile, unit.tile), default=None)
        if enemy:
            goal = enemy.tile
        elif self.is_in_forest and distance(player.tile, POST_TILE) <= skill.reach + skill.ahead + AIMS_FARTHER:
            goal = POST_TILE
        else:
            goal = self._hovered_tile() or player.tile
        way = goal[0] - player.tile[0], goal[1] - player.tile[1]
        return way if way != (0, 0) else player.looks_toward

    def _skill_wait(self, slot: int) -> tuple[float, float]:
        """Seconds until the strong blow is ready, and how long the whole pause is."""
        return max(self.skills_ready_at[slot] - time.monotonic(), 0), skill_of(self.state.player.weapon, slot).pause

    def _rake(self, player: Unit, pile: int) -> None:
        if self.network.send_rake(pile):
            self._keep_hands_busy(STROKE_TIME)
            player.rake(HAY_TILES[pile])

    def _pick(self, player: Unit, vegetable: int) -> None:
        if self.network.send_pick(vegetable):
            self._keep_hands_busy(PICK_TIME, standstill=PICK_TIME)
            player.pick(VEGETABLES[vegetable][0])

    def _gather(self, player: Unit, feather: int) -> None:
        if self.network.send_gather(feather):
            seconds = gather_time(player.weapon)
            self._keep_hands_busy(seconds, standstill=seconds)
            player.gather()

    def _take_wax(self, player: Unit) -> None:
        self.bee_work.is_awaited = False
        if self.network.send_wax():
            seconds = wax_time(player.weapon)
            self._keep_hands_busy(seconds, standstill=seconds)
            player.take_wax()

    def _blow(self, player: Unit) -> None:
        self.seashell.is_awaited = False
        if self._may_blow() and self.network.send_blow():
            seconds = blow_time(player.weapon)
            self._keep_hands_busy(seconds, standstill=seconds)
            self.seashell.blown_at = time.monotonic()
            player.blow()

    def _heave(self, player: Unit) -> None:
        self.stone.is_awaited = False
        if not self.network.send_heave():
            return
        if self.state.quest.can_lift(player.level):
            self._keep_hands_busy(LIFT_TIME, standstill=LIFT_TIME)
            self.stone.tried_at, self.stone.lifted_at = None, time.monotonic()
            self.inscription.stone_goes_up()
            player.lift()
        else:
            self._keep_hands_busy(HEAVE_TIME, standstill=HEAVE_TIME)
            self.stone.tried_at = time.monotonic()
            player.heave()

    def _keep_hands_busy(self, seconds: float, standstill: float = ATTACK_STANDSTILL) -> None:
        """The same hands fight and work."""
        now = time.monotonic()
        self.stands_until, self.hands_free_at = now + standstill, now + seconds

    def _held_direction(self) -> Tile:
        if self.chat and self.chat.is_typing:
            return 0, 0  # these keys are letters now
        dx = max(held_keys["d"], held_keys["right arrow"]) - max(held_keys["a"], held_keys["left arrow"])
        dy = max(held_keys["s"], held_keys["down arrow"]) - max(held_keys["w"], held_keys["up arrow"])
        return dx, dy

    # --- What is under the mouse ---

    @staticmethod
    def _mouse_point() -> Vec3:
        """The mouse as a 3D point right in front of the camera."""
        return (
            camera.position
            + camera.right * mouse.x * camera.fov
            + camera.up * mouse.y * camera.fov
        )

    def _hovered_tile(self, is_anywhere: bool = False) -> Tile | None:
        """Follow a straight line from the mouse, along the camera's view, down to the ground."""
        point = self._mouse_point()
        height = 0.0
        for _ in range(8 if self.shown_place in RELIEFS else 1):  # on a hill the line ends sooner: come nearer and nearer to that place
            ground = point - camera.forward * ((point.y - height) / camera.forward.y)
            height = ground_at(ground.x, -ground.z)
        point = ground
        tile = (floor(point.x), floor(-point.z))
        return tile if is_anywhere or in_bounds(tile) and tile[0] < self.state.place.width else None

    def _hovered_enemy(self) -> Character | Beast | None:
        player = self.state.player
        if not player or not player.is_armed:
            return None  # nothing to fight with
        enemies = self.state.living_enemies.values()
        under_mouse = [
            character for character in self.characters.values()
            if character.unit in enemies and self._is_under_mouse(character)
        ]
        mouse_point = self._mouse_point()

        def from_mouse(character: Character | Beast) -> float:
            offset = character.position + Vec3(0, character.height / 2, 0) - mouse_point
            return hypot(offset.dot(camera.right), offset.dot(camera.up))

        return min(under_mouse, key=from_mouse, default=None)  # wolves often stand one behind another

    def _is_over_boat(self) -> bool:
        """And may the player sail?"""
        tile = self._hovered_tile()
        return self.state.quest.can_sail and self.state.place.boat is not None and tile in tiles_of(self.state.place.boat)

    def _door_under_mouse(self) -> Door | None:
        """Or the opening of the cave. Only one through which the player may go."""
        place = self.state.place
        return next((
            door for door in place.doors
            if self.doorway.is_open(door, self.state.quest) and self._is_near_mouse(*DOORS[place.name, door.leads_to])
        ), None)

    def _is_over_deep(self) -> bool:
        """Over the water where the player may dive."""
        return self.dive.is_open(self.state.place, self.state.quest) and is_over_deep(self._hovered_tile(is_anywhere=True), self.state.place)

    def _speaker_under_mouse(self) -> Speaker | None:
        if self._hovered_enemy():
            return None
        return next((s for s in self.speakers if s.character.enabled and self._is_under_mouse(s.character)), None)

    def _is_under_mouse(self, character: Character | Beast) -> bool:
        return self._is_near_mouse(character.position, character.height, character.half_width)

    def _is_near_mouse(self, position: Vec3, height: float, half_width: float | None = None) -> bool:
        """Is something standing at this position, and this high, under the mouse?"""
        offset = position + Vec3(0, height / 2, 0) - self._mouse_point()
        return (
            abs(offset.dot(camera.right)) < (half_width or height * 0.25)
            and abs(offset.dot(camera.up)) < height * 0.5
        )

    def _may_take_pitchfork(self) -> bool:
        """Aithra has sent the player for it."""
        return self.state.quest.stage == "fetching"

    def _may_blow(self) -> bool:
        """The sea does not answer while a cyclops is here."""
        return (
            self.state.quest.can_call_cyclops and self.state.is_sea_calm and not self.seashell.is_answering
        )

    def _may_eat(self) -> bool:
        """The server also refuses to waste food on someone who is healthy."""
        player = self.state.player
        return self.state.quest.has_food and 0 < player.hp < player.stats.max_hp

    # --- Drawing ---

    def _show_xp(self, player: Unit) -> None:
        gained, self.seen_xp = self.state.xp - self.seen_xp, self.state.xp
        if gained > 0:
            above_head = to_3d(*player.position, height=2.4)
            show_number(above_head, f"+{gained} patirties", GOLD_COLOR, side=0, size=7)

    def _show_effects(self) -> None:
        """The storm, and whatever a cyclops shakes and splashes."""
        self.storm.refresh(is_wanted=self.state.foe is not None)
        player = self.state.player
        for effects in self.effects.values():
            effects.refresh(self.glanced_at if self.attack.shows_sea or not player else player.position)
        for character in self.characters.values():
            if isinstance(character, (BoarLeader, Lycaon)) and player and character.takes_stomp():
                away = distance(player.position, character.unit.position)
                self.shake.add(STOMP_SHAKE * max(1 - away / STOMP_FELT, 0))
        for character in self.people.values():
            if player and character.skill:
                show_landed(character, player.position, self.shake, self.post if self.is_in_forest else None)
        self.shake.apply()

    def _sound_world(self) -> None:
        """Everything is as loud as if the listener stood in the middle of the picture."""
        middle = camera.position + camera.forward * CAMERA_DISTANCE
        if self.is_on_island:
            self.ambience.refresh_island(
                middle, self.storm.strength, self.daylight.night, self.flood.hush, self.campfire.burning
            )
        elif self.is_on_crete:
            self.ambience.refresh_crete(middle)
        elif self.shown_place == "throne":
            self.ambience.refresh_hall(middle)
        elif self.shown_place == "yard":
            self.ambience.refresh_yard(middle)
        elif self.shown_place == "labyrinth":
            self.ambience.refresh_labyrinth()
        elif self.shown_place == "seabed":
            self.ambience.refresh_seabed()
        elif self.shown_place == "cave":
            self.ambience.refresh_cave(middle, self.homecoming.dusk)
        else:
            quest = self.state.quest
            self.ambience.refresh_forest(middle, quest.lesson == "learned" and quest.wolf_hunt == "none")
        sounds.refresh(middle)

    def _match_characters_to_units(self) -> None:
        """Add characters for new units and remove those of units who are gone."""
        for unit_id, character in list(self.characters.items()):
            if self.state.units.get(unit_id) is not character.unit:
                if unit_id in self.effects:
                    self.effects.pop(unit_id).remove()
                character.remove()
                del self.characters[unit_id]
        for unit_id, unit in self.state.units.items():
            if unit_id not in self.characters:
                self.characters[unit_id] = character = FIGURES.get(unit.kind, Character)(unit, self._ring_color(unit))
                if unit.kind == "cyclops":
                    self.effects[unit_id] = CyclopsEffects(character, self.storm, self.shake)

    def _ring_color(self, unit: Unit) -> str:
        if unit.kind != "player":
            return ENEMY_COLOR
        return LOCAL_PLAYER_COLOR if unit is self.state.player else OTHER_PLAYER_COLOR

    def _follow(self, player: Unit) -> None:
        """Keep the player in the middle of the screen, or glance at what comes from the sea."""
        if self.departure.is_sailing:
            self._look_at(self.departure.looks_at(self.forest))
            return
        if self.homeward.is_sailing:
            self._change_view(True, time.dt / GLANCE_TIME)
            self.special_view = max(homeward.VIEW, self.usual_view)
            self._look_at(self.homeward.looks_at(self.crete))
            return
        enemy = self.state.boss
        is_giant_fight = self.shown_place == "cave" and self.state.cave_stage == "fight"
        if self.attack.shows_sea and enemy:
            x, y = enemy.position
            self.glanced_at = (x + 1.3, y + 1.3)  # a little nearer, so the conversation does not cover him
        beaten = self._beaten_leader() if self.collar.is_talking else None
        if beaten:
            place = beaten.neck_place
            self.glanced_at = (place.x - 0.3, -place.z - 0.3)  # the sign stays above the words
        if self.flood.is_watched:  # the player and the shore are both seen
            x, y = player.position
            if self.flood.carried_for:
                drift = self.flood.drifted(player)
                x, y = x + drift.x * DRIFT_FOLLOWED, y - drift.z * DRIFT_FOLLOWED
            part = 0.5 + 0.5 * self.flood.closer
            self.glanced_at = tuple(shore + (place - shore) * part for shore, place in zip(FAR_SHORE, (x, y)))
        is_flying = self.is_in_forest and self.icarus is not None and self.icarus.flight.is_watched
        if is_flying:
            self.glanced_at = self.icarus.flight.looks_at(player.position)
        is_homecoming = self.shown_place == "cave" and self.homecoming.is_watched
        if is_homecoming:
            self.glanced_at = self.homecoming.looks_at(player, self.state.polyphemus)
        if self.landed_at is not None and self.departure.is_under_way:
            self.landed_at = time.monotonic()  # it is still dark
        shows_palace = self.is_on_crete and self.landed_at is not None and time.monotonic() < self.landed_at + SEES_PALACE_FOR
        if shows_palace:
            self.glanced_at = LOOKS_AT_PALACE
        throw = self.minos.scene_now if self.shown_place == "throne" else None
        if self.shown_place == "seabed" and self.amphitrite.gift.is_on:
            throw = self.amphitrite.gift
        if self.shown_place == "yard" and self.ariadne.gift.is_on:
            throw = self.ariadne.gift
        if throw:
            self.glanced_at, self.special_view = throw.looks_at, throw.view
        shows_flight = self.is_on_crete and self.fly_over.is_watched
        if shows_flight:
            self.glanced_at = self.fly_over.looks_at
        shows_asterius = self.shown_place == "labyrinth" and self.asterius.is_watched
        if shows_asterius:
            self.glanced_at = self.asterius.looks_at(player, self.state.bull)
        sees_asterius = shows_asterius or self.shown_place == "labyrinth" and self.asterius.is_fighting
        if self.dive.shows_depth:
            self.glanced_at = LOOKS_AT_SEA_PALACE
        shows_poseidon = self.shown_place == "seabed" and self.poseidon.is_on
        if shows_poseidon:
            self.glanced_at, self.special_view = self.poseidon.looks_at(player), max(self.poseidon.view, self.usual_view)
        change = time.dt / (FLOOD_GLANCE_TIME if self.flood.is_undisturbed else GLANCE_TIME)
        looks_away = self.attack.shows_sea or beaten or self.flood.is_watched or is_flying or is_homecoming or shows_palace or throw is not None or shows_poseidon or shows_asterius or shows_flight or self.dive.shows_depth
        self.glance = clamp(self.glance + (change if looks_away else -change), 0, 1)
        part = self.glance ** 2 * (3 - 2 * self.glance)  # starts and stops gently
        if beaten or self.flood.is_watched:
            wide = FLOOD_VIEW + (CARRIED_VIEW - FLOOD_VIEW) * self.flood.closer
            self.special_view = min(COLLAR_VIEW, self.usual_view) if beaten else max(wide, self.usual_view)
        if is_flying:
            self.special_view = max(FLIGHT_VIEW, self.usual_view)
        if is_homecoming:
            self.special_view = max(HOMECOMING_VIEW, self.usual_view)
        if shows_palace:
            self.special_view = max(PALACE_VIEW, self.usual_view)
        if shows_flight:
            self.special_view = max(FLY_OVER_VIEW, self.usual_view)
        if sees_asterius:
            self.special_view = self.asterius.view
        if self.dive.shows_depth:
            self.special_view = max(SEA_PALACE_VIEW, self.usual_view)
        if is_giant_fight:  # he is so tall that he would not fit in the usual picture
            enemy = self.state.polyphemus
            self.special_view = max(HOMECOMING_VIEW, self.usual_view)
        self._change_view(bool(beaten) or self.flood.is_watched or is_flying or is_homecoming or is_giant_fight or shows_palace or throw is not None or shows_poseidon or sees_asterius or shows_flight or self.dive.shows_depth, change)
        (x, y), (far_x, far_y) = self._between_fighters(player, enemy), self.glanced_at
        self._look_at((x + (far_x - x) * part, y + (far_y - y) * part))

    def _beaten_leader(self) -> BoarLeader | None:
        return next((c for c in self.characters.values() if c.unit is self.collar.leader), None)

    def _change_view(self, is_wanted: bool, change: float) -> None:
        """Show the sign on the collar big, or a wide view of the wave, and then the island again as before."""
        if self.closeness == 0:
            self.usual_view = camera.fov
            if not is_wanted:
                return
        self.closeness = clamp(self.closeness + (change if is_wanted else -change), 0, 1)
        part = self.closeness ** 2 * (3 - 2 * self.closeness)
        camera.fov = self.usual_view + (self.special_view - self.usual_view) * part

    def _between_fighters(self, player: Unit, enemy: Unit | None) -> tuple[float, float]:
        """In a fight the camera moves toward the enemy, so all of him fits in the picture."""
        x, y = player.position
        wanted = (0.0, 0.0)
        if enemy and player.is_alive and distance(player.position, enemy.position) < SEES_ENEMY_AT:
            wanted = ((enemy.position[0] - x) * FIGHT_VIEW, (enemy.position[1] - y) * FIGHT_VIEW)
        part = min(time.dt * 2, 1)
        self.fight_view = tuple(now + (goal - now) * part for now, goal in zip(self.fight_view, wanted))
        return x + self.fight_view[0], y + self.fight_view[1]

    @staticmethod
    def _look_at(position: tuple[float, float]) -> None:
        middle = to_3d(*position, height=0.8)
        camera.position = middle - camera.forward * CAMERA_DISTANCE
        scene.setShaderInput("seen_middle", middle)
