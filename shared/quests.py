"""The morning's work (vegetables, then the pitchfork and hay), the cyclops who comes after it, the heavy stone,
the leader of the boars, and in the forest the lesson of Heracles, the wolves, Lycaon, the meeting with Icarus, the cave he saw
the way to Crete, and the ring of Minos.

Every player has their own progress; the server checks and saves it.
"""
from dataclasses import dataclass, replace
from typing import Literal

from shared.bull_yard import ARIADNE_TILE, DAEDALUS_TILE
from shared.crete import ARIADNE_ASIDE_TILE, CRETE_ICARUS_TILE, THESEUS_CROWD_TILE, THESEUS_SHIP_TILE
from shared.labyrinth import THESEUS_TILE
from shared.seabed import AMPHITRITE_TILE, POSEIDON_TILE
from shared.throne_hall import MINOS_TILE
from shared.forest import BUSH_TILE, FEATHERS, HERACLES_TILE, ICARUS_TILE, SHORE_TILE, WAX_TILE
from shared.profile import Profile
from shared.skills import WAVE_SLOT
from shared.units import GIFTS, Weapon, distance
from shared.world import (
    AITHRA_TILE, HAY_TILES, HEAVE_TILE, PITCHFORK_TILE, SHELL_TILE, VEGETABLES, PlaceName, Tile,
)

TALK_DISTANCE = 2.3  # tiles
POSEIDON_TALK_DISTANCE = 6.5  # he comes out while the player still stands by his wife
SpeakerName = Literal["aithra", "heracles", "icarus", "minos", "ariadne", "daedalus", "theseus", "amphitrite", "poseidon"]
SPEAKERS: dict[SpeakerName, tuple[PlaceName, Tile]] = {  # who talks, and where they are at first
    "aithra": ("island", AITHRA_TILE), "heracles": ("forest", HERACLES_TILE), "icarus": ("forest", ICARUS_TILE),
    "minos": ("throne", MINOS_TILE), "ariadne": ("yard", ARIADNE_TILE), "daedalus": ("yard", DAEDALUS_TILE),
    "theseus": ("labyrinth", THESEUS_TILE),
    "amphitrite": ("seabed", AMPHITRITE_TILE), "poseidon": ("seabed", POSEIDON_TILE),
}
RAKE_DISTANCE = 1.5
TAKE_DISTANCE = 1.5
BLOW_DISTANCE = 1.0  # not from a corner
STROKES_PER_PILE = 3  # with the pitchfork, until loose hay becomes a neat pile
STROKE_TIME = 1.2  # seconds
PICK_TIME = 2.2  # seconds to pull out one vegetable and throw it into the basket
BLOW_TIME = 2.8  # seconds to take the shell, blow into it and put it back
STICKING_TIME = 0.55  # seconds to stick a sword into the ground, or to pull it out
HEAVE_TIME = 3.6  # seconds of trying to lift the stone
GATHER_TIME = 2.05  # seconds to take a feather from the ground and put it behind the belt
WAX_TIME = 2.6  # seconds to break off a piece of wax in the hollow and put it behind the belt
WAX_SETS_IN = 25.0  # seconds until the wings of Icarus hold together
LIFT_TIME = 8.2  # seconds to lift it, take the gift and raise it
LEAPS = 3  # over the bull before Ariadne is content
WITHOUT_WEAPONS: frozenset[PlaceName] = frozenset({"yard", "labyrinth"})  # they stay by the door: nobody can leap with one in the hands
DRILLS = 3  # how many times each of the two strong blows has to hit the post before Heracles is content
LIFT_LEVEL = 4  # nobody weaker can lift it
WOLVES = 4  # how many of them have to be beaten; a whole pack
FOOD_HEALING = 60  # HP from Aithra's bundle of bread and cheese

# new: has not talked to Aithra yet; picking: gathers vegetables in the garden;
# picked: has to tell Aithra, who gives food; fetching: she sent the player for the pitchfork;
# raking: gathers the hay; raked: has to tell Aithra; done: she knows, and a cyclops comes from the sea;
# won: helped to beat him and has to talk to Aithra; told: she has told a part of the truth and about the stone;
# tried: could not lift the stone and has to tell Aithra; growing: has to become stronger first;
# lifted: has got the gift from under the stone and has to show it to Aithra; gifted: she has seen it,
# and the leader of the boars comes; proved: has beaten him with the new weapon and has to tell Aithra about his collar;
# warned: she has recognized the sign on it, and the last night comes;
# returned: the wave carried the player away, to the forest. The first chapter is over, and the boat sails both ways.
Stage = Literal[
    "new", "picking", "picked", "fetching", "raking", "raked", "done", "won", "told", "tried", "growing",
    "lifted", "gifted", "proved", "warned", "returned",
]


# What Heracles teaches. practice: the player already knows the strong blows and tries them on the post;
# learned: he has seen enough.
Lesson = Literal["none", "practice", "learned"]

# After the lesson. hunting: Heracles has shown the way to the wolves; beaten: the player has to tell him; told: he knows.
WolfHunt = Literal["none", "hunting", "beaten", "told"]

# The leader of the wolves. met: he has come for this player and has to be beaten;
# beaten: the player has to tell Heracles; told: he knows.
LycaonHunt = Literal["none", "met", "beaten", "told"]

# met: he has told who he is and waits for feathers; feathered: he has got them and waits for wax; waxed: he has everything, but the wax
# has to set; ready: it has set; flown: he has flown and fallen into a bush; seen: he has told what he saw from above;
# aboard: he has agreed to sail to Crete; departed: they have sailed away, and the second chapter is over.
IcarusTask = Literal["none", "met", "feathered", "waxed", "ready", "flown", "seen", "aboard", "departed"]

# The third chapter. landed: the boat has come to Crete; told: Icarus has asked to find his father.
CreteTask = Literal["none", "landed", "told"]

# The ring that Minos has thrown into the sea. given: Amphitrite has given it to the player, and Poseidon comes;
# heard: he has talked with the player and promised the wave; returned: Minos has the ring again.
RingTask = Literal["none", "given", "heard", "returned"]

# The leap over a bull. told: Ariadne has explained it; learned: the player has done it enough times.
LeapTask = Literal["none", "told", "learned"]


# The Minotaur, whose real name is Asterius. calmed: somebody has called him by it, and he has seen the stars; led: everybody is out of
# the labyrinth, and the crowd cheers; cheered: Theseus has said what he thinks about it; told: Ariadne knows how her brother died;
# asked: Minos has told who came to him; parted: Theseus sails home; sailed: the third chapter is over.
AsteriusTask = Literal["none", "calmed", "led", "cheered", "told", "asked", "parted", "sailed"]


@dataclass(frozen=True)
class Quest:
    stage: Stage = "new"
    strokes: tuple[int, ...] = (0,) * len(HAY_TILES)  # how many each pile already got
    picked: tuple[bool, ...] = (False,) * len(VEGETABLES)  # which vegetables are in the basket
    has_food: bool = False  # the bundle from Aithra; when it is eaten, she gives a new one
    place: PlaceName = "island"  # where the player is; see places.py
    has_met_heracles: bool = False
    lesson: Lesson = "none"
    drills: tuple[int, int] = (0, 0)  # how many times each strong blow has hit the post
    wolf_hunt: WolfHunt = "none"
    wolves_beaten: int = 0
    lycaon: LycaonHunt = "none"
    icarus: IcarusTask = "none"
    feathers: tuple[bool, ...] = (False,) * len(FEATHERS)  # which ones the player has found
    has_wax: bool = False  # from the hollow tree
    has_seen_cave: bool = False  # has been inside
    knows_father: bool = False  # Polyphemus has told whose children they are
    crete: CreteTask = "none"
    has_met_minos: bool = False  # he has thrown his ring into the sea
    ring: RingTask = "none"
    leap: LeapTask = "none"
    leaps: int = 0  # over the bull
    has_thread: bool = False  # the ball from Ariadne, for the labyrinth
    has_met_daedalus: bool = False  # he knows that his son has wings
    has_met_theseus: bool = False
    asterius: AsteriusTask = "none"

    @property
    def has_pitchfork(self) -> bool:
        return self.stage in ("raking", "raked", "done") or self.has_won

    # --- Vegetables ---

    def can_pick(self, vegetable: int) -> bool:
        return self.stage == "picking" and not self.picked[vegetable]

    def after_picking(self, vegetable: int) -> "Quest":
        picked = tuple(was or i == vegetable for i, was in enumerate(self.picked))
        return replace(self, picked=picked, stage="picked" if all(picked) else self.stage)

    def after_eating(self) -> "Quest":
        return replace(self, has_food=False)

    # --- Hay ---

    def is_gathered(self, pile: int) -> bool:
        return self.strokes[pile] >= STROKES_PER_PILE

    @property
    def piles_gathered(self) -> int:
        return sum(self.is_gathered(pile) for pile in range(len(self.strokes)))

    def can_rake(self, pile: int) -> bool:
        return self.stage == "raking" and not self.is_gathered(pile)

    def after_stroke(self, pile: int) -> "Quest":
        strokes = tuple(count + (i == pile) for i, count in enumerate(self.strokes))
        quest = replace(self, strokes=strokes)
        return replace(quest, stage="raked") if quest.piles_gathered == len(HAY_TILES) else quest

    def after_taking_pitchfork(self) -> "Quest":
        return replace(self, stage="raking") if self.stage == "fetching" else self

    # --- Conversations ---

    @property
    def gets_more_food(self) -> bool:
        """The first bundle is the reward for the vegetables; later she refills an empty one.

        A player who has news for her ("raked", "won", "tried", "lifted", "proved") tells it first and gets food the next time.
        """
        return not self.has_food and self.stage in ("fetching", "raking", "done", "told", "growing", "gifted", "warned", "returned")

    def after_talk(self, is_hunted: bool = False, speaker: SpeakerName | None = None) -> "Quest":
        """What changes when a conversation ends. speaker: with whom; None = with Aithra or Heracles, whoever is in this place.

        is_hunted: a cyclops came for this player. Aithra gives no new food until he is gone.
        """
        if speaker == "icarus":
            return self._after_icarus()
        if speaker == "minos":
            return self._after_minos()
        if speaker == "ariadne":
            return self._after_ariadne()
        if speaker == "daedalus":
            return replace(self, has_met_daedalus=True) if self.has_thread else self
        if speaker == "theseus":
            return self._after_theseus()
        if speaker == "amphitrite":
            return replace(self, ring="given") if self.ring == "none" and self.can_dive else self
        if speaker == "poseidon":
            return replace(self, ring="heard") if self.ring == "given" else self
        if self.place == "forest":
            return self._after_heracles()
        if self.gets_more_food and not is_hunted:
            return replace(self, has_food=True)
        match self.stage:
            case "new":
                return replace(self, stage="picking")
            case "picked":
                return replace(self, stage="fetching", has_food=True)
            case "raked":
                return replace(self, stage="done")
            case "won":
                return replace(self, stage="told")
            case "tried":
                return replace(self, stage="growing")
            case "lifted":
                return replace(self, stage="gifted")
            case "proved":
                return replace(self, stage="warned")
            case _:
                return self

    # --- The lesson of Heracles ---

    @property
    def knows_skills(self) -> bool:
        return self.lesson != "none"

    @property
    def knows_wave(self) -> bool:
        """Poseidon has given it."""
        return self.ring in ("heard", "returned")

    @property
    def known_skills(self) -> tuple[int, ...]:
        """Their slots, see shared/skills.py."""
        return (0, 1) * self.knows_skills + (WAVE_SLOT,) * self.knows_wave

    @property
    def is_drilled(self) -> bool:
        return all(count >= DRILLS for count in self.drills)

    def _after_heracles(self) -> "Quest":
        if not self.has_met_heracles:
            return replace(self, has_met_heracles=True)
        if self.lesson == "none":
            return replace(self, lesson="practice")
        if self.lesson == "practice" and self.is_drilled:
            return replace(self, lesson="learned")
        if self.lesson == "learned" and self.wolf_hunt == "none":
            return replace(self, wolf_hunt="hunting")
        if self.lycaon == "beaten":
            return replace(self, lycaon="told")
        if self.wolf_hunt == "beaten" and self.lycaon == "none":
            return replace(self, wolf_hunt="told")
        return self

    def after_drill(self, slot: int) -> "Quest":
        """A strong blow has hit the post. slot: which one, 0 or 1."""
        if self.lesson != "practice":
            return self
        first, second = (min(count + (i == slot), DRILLS) for i, count in enumerate(self.drills))
        return replace(self, drills=(first, second))

    # --- The wolves ---

    @property
    def meets_wolves(self) -> bool:
        """Heracles has told about them. They leave everyone else in peace."""
        return self.wolf_hunt != "none"

    def after_beating_wolf(self) -> "Quest":
        if self.wolf_hunt != "hunting":
            return self
        beaten = self.wolves_beaten + 1
        return replace(self, wolves_beaten=beaten, wolf_hunt="beaten" if beaten >= WOLVES else "hunting")

    # --- Lycaon ---

    @property
    def awaits_lycaon(self) -> bool:
        """The whole pack is beaten, but its leader is not."""
        return self.wolf_hunt in ("beaten", "told") and self.lycaon in ("none", "met")

    def after_meeting_lycaon(self) -> "Quest":
        return replace(self, lycaon="met") if self.awaits_lycaon else self

    def after_beating_lycaon(self) -> "Quest":
        return replace(self, lycaon="beaten") if self.awaits_lycaon else self

    # --- Icarus ---

    @property
    def knows_third_path(self) -> bool:
        """The story of Lycaon is over. Before that, nobody sees Icarus or his feathers."""
        return self.lycaon == "told"

    @property
    def has_met_icarus(self) -> bool:
        return self.icarus != "none"

    @property
    def seeks_icarus(self) -> bool:
        return self.knows_third_path and not self.has_met_icarus

    @property
    def gathers_feathers(self) -> bool:
        return self.icarus == "met" and not all(self.feathers)

    @property
    def has_all_feathers(self) -> bool:
        """And Icarus does not know it yet."""
        return self.icarus == "met" and all(self.feathers)

    def can_gather(self, feather: int) -> bool:
        return self.gathers_feathers and not self.feathers[feather]

    def after_gathering(self, feather: int) -> "Quest":
        return replace(self, feathers=tuple(was or i == feather for i, was in enumerate(self.feathers)))

    @property
    def seeks_wax(self) -> bool:
        return self.icarus == "feathered" and not self.has_wax

    @property
    def brings_wax(self) -> bool:
        """And Icarus has not got it yet."""
        return self.icarus == "feathered" and self.has_wax

    def after_taking_wax(self) -> "Quest":
        return replace(self, has_wax=True) if self.seeks_wax else self

    @property
    def awaits_wings(self) -> bool:
        return self.icarus == "waxed"

    def after_wax_has_set(self) -> "Quest":
        return replace(self, icarus="ready") if self.awaits_wings else self

    @property
    def is_icarus_in_bush(self) -> bool:
        return self.icarus == "flown" or self.icarus == "seen" and not self.knows_father

    def _after_icarus(self) -> "Quest":
        if self.place == "crete":
            return replace(self, crete="told") if self.crete == "landed" else self
        if self.seeks_icarus:
            return replace(self, icarus="met")
        if self.brings_wax:
            return replace(self, icarus="waxed")
        if self.icarus in ("ready", "flown"):
            return replace(self, icarus="flown" if self.icarus == "ready" else "seen")
        if self.seeks_companion:
            return replace(self, icarus="aboard")
        return replace(self, icarus="feathered") if self.has_all_feathers else self

    # --- The cave ---

    @property
    def can_enter_cave(self) -> bool:
        """Icarus has seen it from above. Before that, a stone closes it."""
        return self.icarus in ("seen", "aboard", "departed")

    @property
    def seeks_cave(self) -> bool:
        return self.can_enter_cave and not self.has_seen_cave

    @property
    def left_cave_early(self) -> bool:
        """Has been there, but has not heard everything yet."""
        return self.has_seen_cave and not self.knows_father and self.place != "cave"

    def after_story(self) -> "Quest":
        return replace(self, knows_father=True)

    def after_door(self, leads_to: PlaceName) -> "Quest":
        """Into the cave or the palace, or out of it: the way out is never closed."""
        is_open = {"cave": self.can_enter_cave, "yard": self.can_enter_yard, "labyrinth": self.has_met_daedalus}
        if self.place == "labyrinth":  # its only door leads back to the yard
            is_open["yard"] = True
        if not is_open.get(leads_to, True):
            return self
        return replace(self, place=leads_to, has_seen_cave=self.has_seen_cave or leads_to == "cave")

    # --- The ring of Minos ---

    @property
    def awaits_poseidon(self) -> bool:
        """Amphitrite has given the ring and says nothing more. He comes out of the dark."""
        return self.ring == "given"

    @property
    def has_met_poseidon(self) -> bool:
        return self.ring in ("heard", "returned")

    @property
    def brings_ring(self) -> bool:
        """And Minos has not got it yet."""
        return self.ring == "heard"

    def _after_minos(self) -> "Quest":
        if self.asterius == "told":
            return replace(self, asterius="asked")
        return replace(self, ring="returned") if self.brings_ring else replace(self, has_met_minos=True)

    # --- The yard with the bulls ---

    @property
    def can_enter_yard(self) -> bool:
        """The labyrinth is behind it, and Minos lets there only those who have brought the ring."""
        return self.ring == "returned"

    @property
    def has_met_ariadne(self) -> bool:
        return self.leap != "none"

    def _after_ariadne(self) -> "Quest":
        if self.asterius == "cheered":
            return replace(self, asterius="told")
        if self.leap == "none":
            return replace(self, leap="told")
        return replace(self, has_thread=True) if self.awaits_thread else self

    @property
    def awaits_thread(self) -> bool:
        """Ariadne is content, but has not given it yet."""
        return self.has_learned_leap and not self.has_thread

    @property
    def has_learned_leap(self) -> bool:
        return self.leap == "learned"

    @property
    def learns_leap(self) -> bool:
        return self.leap == "told"

    def after_leap(self) -> "Quest":
        if not self.learns_leap:
            return self
        return replace(self, leaps=self.leaps + 1, leap="learned" if self.leaps + 1 >= LEAPS else "told")

    # --- Asterius ---

    @property
    def awaits_asterius(self) -> bool:
        """Theseus has told about him, but nobody has called him by his name yet."""
        return self.has_met_theseus and self.asterius == "none"

    @property
    def leads_out(self) -> bool:
        """He lies under the stars. Theseus does not know it yet, and everybody still sits in the dark."""
        return self.asterius == "calmed"

    @property
    def is_free(self) -> bool:
        """Everybody is out of the labyrinth."""
        return self.asterius not in ("none", "calmed")

    @property
    def is_leaving_crete(self) -> bool:
        """There is nothing more to do in the palace. The ship of Theseus is ready."""
        return self.asterius in ("asked", "parted", "sailed")

    @property
    def can_go_home(self) -> bool:
        """The end of the third chapter is only a boat away."""
        return self.asterius == "parted" and self.place == "crete"

    def after_calming(self) -> "Quest":
        return replace(self, asterius="calmed") if self.awaits_asterius else self

    def after_leading_out(self) -> "Quest":
        return replace(self, asterius="led", place="crete") if self.leads_out and self.place == "labyrinth" else self

    def after_going_home(self) -> "Quest":
        return replace(self, asterius="sailed", place="island") if self.can_go_home else self

    def _after_theseus(self) -> "Quest":
        if self.asterius == "led":
            return replace(self, asterius="cheered")
        if self.asterius == "asked":
            return replace(self, asterius="parted")
        return replace(self, has_met_theseus=True)

    # --- The bottom of the sea ---

    @property
    def can_dive(self) -> bool:
        """The ring of Minos lies there. Before that, nobody needs to go down."""
        return self.has_met_minos

    def after_diving(self, leads_to: PlaceName) -> "Quest":
        """Down, or up again: the way up is never closed."""
        return replace(self, place=leads_to) if self.can_dive or leads_to != "seabed" else self

    # --- To Crete ---

    @property
    def has_fleece(self) -> bool:
        """Polyphemus gives it when he lets the player go. It becomes the sail of the boat."""
        return self.knows_father and self.place != "cave" and not self.has_departed

    @property
    def is_icarus_on_shore(self) -> bool:
        """Of the forest."""
        return self.knows_father and not self.has_departed

    @property
    def seeks_companion(self) -> bool:
        """Nobody sails to Crete alone."""
        return self.knows_father and self.icarus == "seen"

    @property
    def can_depart(self) -> bool:
        return self.icarus == "aboard" and self.place == "forest"

    @property
    def has_departed(self) -> bool:
        return self.icarus == "departed"

    def after_departure(self) -> "Quest":
        return replace(self, icarus="departed", place="crete", crete="landed") if self.can_depart else self

    # --- The cyclops ---

    @property
    def awaits_cyclops(self) -> bool:
        return self.stage == "done"

    @property
    def has_won(self) -> bool:
        return self.stage in ("won", "told", "tried", "growing") or self.has_gift

    @property
    def can_call_cyclops(self) -> bool:
        """The story of the cyclops is over. He does not come by himself any more, only when the shell calls."""
        return self.has_won and self.stage != "won"

    def after_victory(self) -> "Quest":
        return replace(self, stage="won") if self.awaits_cyclops else self

    # --- Growing stronger ---

    @property
    def meets_boars(self) -> bool:
        """Aithra has told about the wild boars in the meadows."""
        return self.stage == "growing" or self.has_gift

    # --- The stone ---

    @property
    def can_heave(self) -> bool:
        """Aithra has told about the stone. Everyone may try again and again, until it gives its gift."""
        return self.stage in ("told", "tried", "growing")

    def can_lift(self, level: int) -> bool:
        """The first attempt never succeeds, even if the player is already strong."""
        return self.stage == "growing" and level >= LIFT_LEVEL

    def after_heaving(self) -> "Quest":
        """The stone did not move."""
        return replace(self, stage="tried") if self.stage == "told" else self

    def after_lifting(self) -> "Quest":
        return replace(self, stage="lifted")

    @property
    def has_gift(self) -> bool:
        return self.stage in ("lifted", "gifted", "proved", "warned", "returned")

    # --- The leader of the boars ---

    @property
    def awaits_leader(self) -> bool:
        return self.stage == "gifted"

    @property
    def is_night(self) -> bool:
        """Aithra has told to stay near home, and it gets dark. Every player has their own night."""
        return self.stage == "warned"

    def after_the_wave(self) -> "Quest":
        return replace(self, stage="returned", place="forest") if self.is_night else self

    # --- The boat ---

    @property
    def can_sail(self) -> bool:
        """Whoever has been in the forest, or was brought back before there was one, knows the way."""
        return self.stage == "returned"

    def after_sailing(self, place: PlaceName) -> "Quest":
        if not self.can_sail:
            return self
        # Some players had sailed away before there was Crete, so they land only now.
        return replace(self, place=place, crete="landed" if place == "crete" and self.crete == "none" else self.crete)

    def after_beating_leader(self) -> "Quest":
        return replace(self, stage="proved") if self.awaits_leader else self


def weapon_of(quest: Quest, profile: Profile) -> Weapon | None:
    if quest.place in WITHOUT_WEAPONS:
        return None
    if quest.has_gift:
        return GIFTS[profile.keepsake]
    return "pitchfork" if quest.has_pitchfork else None


def home_of(speaker: SpeakerName, quest: Quest) -> PlaceName:
    """In which place this player finds them."""
    if speaker in ("theseus", "ariadne") and quest.is_free:
        return "crete"
    return "crete" if speaker == "icarus" and quest.has_departed else SPEAKERS[speaker][0]


def place_of(speaker: SpeakerName, quest: Quest) -> Tile:
    """And where in it."""
    if speaker == "theseus" and quest.is_free:
        return THESEUS_SHIP_TILE if quest.is_leaving_crete else THESEUS_CROWD_TILE
    if speaker == "ariadne" and quest.is_free:
        return ARIADNE_ASIDE_TILE
    if speaker == "icarus" and quest.has_departed:
        return CRETE_ICARUS_TILE
    if speaker == "icarus" and quest.is_icarus_on_shore:
        return SHORE_TILE
    return BUSH_TILE if speaker == "icarus" and quest.is_icarus_in_bush else SPEAKERS[speaker][1]


def is_gone(speaker: SpeakerName, quest: Quest) -> bool:
    """They have flown or sailed away, and the player does not find them any more."""
    if speaker in ("icarus", "daedalus"):
        return quest.is_leaving_crete
    return speaker == "theseus" and quest.asterius == "sailed"


def is_silent(speaker: SpeakerName, quest: Quest) -> bool:
    """Only one of the two at the bottom of the sea talks while the player waits for Poseidon.

    Daedalus only works until the player has the thread.
    """
    if is_gone(speaker, quest):
        return True
    if speaker == "daedalus":
        return not quest.has_thread
    return speaker == "amphitrite" and quest.awaits_poseidon or speaker == "poseidon" and quest.ring == "none"


def talk_distance(speaker: SpeakerName, quest: Quest) -> float:
    return POSEIDON_TALK_DISTANCE if speaker == "poseidon" and quest.awaits_poseidon else TALK_DISTANCE


def can_talk(tile: Tile, speaker: SpeakerName, quest: Quest) -> bool:
    """The player has to be in the same place too."""
    return not is_silent(speaker, quest) and distance(tile, place_of(speaker, quest)) <= talk_distance(speaker, quest)


def who_listens(tile: Tile, quest: Quest) -> SpeakerName | None:
    """With whom somebody on this tile talks."""
    return next((name for name in SPEAKERS if home_of(name, quest) == quest.place and can_talk(tile, name, quest)), None)


def can_take_pitchfork(tile: Tile) -> bool:
    return distance(tile, PITCHFORK_TILE) <= TAKE_DISTANCE


def blow_time(weapon: Weapon | None) -> float:
    """Whoever has a sword in each hand must first put one of them away, and then take it again."""
    return BLOW_TIME + (2 * STICKING_TIME if weapon == "swords" else 0)


def gather_time(weapon: Weapon | None) -> float:
    """The same is true for a feather."""
    return GATHER_TIME + (1.3 if weapon == "swords" else 0)


def wax_time(weapon: Weapon | None) -> float:
    """And for wax."""
    return WAX_TIME + (1.3 if weapon == "swords" else 0)


def can_reach_wax(tile: Tile) -> bool:
    return tile == WAX_TILE


def can_reach_shell(tile: Tile) -> bool:
    return distance(tile, SHELL_TILE) <= BLOW_DISTANCE


def can_reach_stone(tile: Tile) -> bool:
    return tile == HEAVE_TILE


def can_reach_pile(tile: Tile, pile: int) -> bool:
    return distance(tile, HAY_TILES[pile]) <= RAKE_DISTANCE


def picking_place(vegetable: int) -> Tile:
    """Where to stand to pick it: every vegetable grows at the lower edge of its bed."""
    x, y = VEGETABLES[vegetable][0]
    return x, y + 1
