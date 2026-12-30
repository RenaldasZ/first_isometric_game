from ursina import Entity, Text, Vec3, camera, color, time, window

from client.config import ENEMY_COLOR, GOLD_COLOR, HP_COLOR
from client.core.state import GameState
from client.core.unit import Unit
from client.story.conversations import BOAR_LEADER, CYCLOPS, LYCAON, MINOTAUR, POLYPHEMUS
from client.story.tasks import task_text, task_title
from client.ui.lettering import TITLE_FONT, shrink_to_fit
from client.ui.skill_slots import SkillSlots
from client.world.cleanup import set_enabled
from shared.levels import DAMAGE_PER_LEVEL, HP_PER_LEVEL, level_progress
from shared.quests import Quest

HP_BAR_SIZE = (0.5, 0.035)
XP_BAR_HEIGHT = 0.009
LEVEL_MESSAGE_TIME = 4.0  # seconds
TASK_SIZE = (0.50, 0.085)
BOSS_BAR_SIZE = (0.62, 0.022)
BOSS_NAMES = {"cyclops": CYCLOPS, "boar_leader": BOAR_LEADER, "lycaon": LYCAON, "polyphemus": POLYPHEMUS, "minotaur": MINOTAUR}
WOUND_SPEED = 0.3  # how fast the pale part of that bar follows the red one, screen heights per second
HELP = (
    "WASD: eiti     Pelė: eiti, pulti, kalbėtis     Tarpas: pulti     "
    "E: kalbėtis, imti, dirbti     Enter: rašyti     Ratukas: priartinti     M: garsas     Alt+Enter: visas ekranas"
)


class Hud(Entity):
    """What is always on the screen during the game. It fits the shape of the window it was made for."""

    def __init__(self) -> None:
        super().__init__(parent=camera.ui)
        self.aspect_ratio = window.aspect_ratio
        top = window.top_left + Vec3(0.02, -0.02, 0)
        self._panel(top, (0.36, 0.085))
        self._status = Text(parent=self, position=top + Vec3(0.012, -0.010, 0), line_height=1.15)

        corner = window.top_right + Vec3(-0.02 - TASK_SIZE[0], -0.02, 0)
        self._task_panel = self._panel(corner, TASK_SIZE)
        self._task_title = Text(
            parent=self, position=corner + Vec3(0.015, -0.010, 0), color=color.hex(GOLD_COLOR),
            scale=0.9, font=TITLE_FONT,
        )
        self._task = Text(parent=self, position=corner + Vec3(0.015, -0.045, 0))

        bottom = window.bottom_left + Vec3(0.02, 0.065, 0)
        text = Text(HELP, parent=self, position=bottom + Vec3(0.012, -0.008, 0))
        shrink_to_fit(text, window.aspect_ratio - 0.064)
        self._panel(bottom, (text.width * text.scale_x + 0.024, 0.045))

        left = Vec3(-HP_BAR_SIZE[0] / 2, -0.37, 0)
        self._life = Entity(parent=self)  # everything about HP
        back = self._panel(left + Vec3(-0.006, 0.006 + HP_BAR_SIZE[1] / 2, 0),
                           (HP_BAR_SIZE[0] + 0.012, HP_BAR_SIZE[1] + 0.012))
        back.parent = self._life
        self._hp_fill = Entity(
            parent=self._life, model="quad", color=color.hex(HP_COLOR), origin=(-0.5, 0),
            position=left, scale=HP_BAR_SIZE,
        )
        self._hp_text = Text(
            parent=self._life, origin=(0, 0), position=(0, left.y, -1), scale=0.9, font=TITLE_FONT
        )
        self._make_level(left)
        self.skills = SkillSlots(self._life, Vec3(left.x - 0.175, left.y, 0))
        self._boss = self._make_boss_bar(Vec3(0, 0.435, 0))
        self._food = self._make_food(Vec3(HP_BAR_SIZE[0] / 2 + 0.03, left.y, 0))
        self._hint = Text(parent=self, origin=(0, 0), position=(0, -0.30, -1), scale=1.2)
        self._hint_back = self._strip(self._hint)
        self._message = Text(parent=self, origin=(0, 0), position=(0, 0.31, -1), scale=1.9, font=TITLE_FONT)
        self._message_back = self._strip(self._message)

    def show(self, is_connected: bool, state: GameState, quest: Quest, hint: str, is_talking: bool) -> None:
        """quest: what the screen should say about the task now."""
        self._set(self._hint, hint, self._hint_back)
        set_enabled(self._life, not is_talking)  # the conversation needs this place
        set_enabled(self._food, state.quest.has_food and not is_talking)
        self._show_boss(None if is_talking else state.strong_foe)
        task = task_text(quest, state.player.level if state.player else 1, state.boss is not None, state.is_hunted, state.has_seen_depth)
        self._set(self._task_title, task_title(quest, state.is_hunted))
        self._set(self._task, task)
        self._task_panel.enabled = self._task_title.enabled = bool(task)
        self._set(
            self._status,
            f"Prisijungta\nŽaidėjų čia: {state.player_count}" if is_connected
            else "Jungiamasi prie serverio...",
        )
        player = state.player
        if player:
            share = player.hp / player.stats.max_hp
            self._hp_fill.scale_x = HP_BAR_SIZE[0] * share
            self._hp_fill.enabled = player.is_alive
            self._set(self._hp_text, f"HP {player.hp} / {player.stats.max_hp}")
            self._show_level(player.level, state.xp)
            news = self._level_news if self._news_left > 0 else ""
            self._set(self._message, news if player.is_alive else "Žuvai! Tuoj atgimsi...", self._message_back)

    def announce(self, news: str) -> None:
        """Big words in the middle for a moment."""
        self._level_news, self._news_left = news, LEVEL_MESSAGE_TIME

    def _make_level(self, left: Vec3) -> None:
        """A thin golden line under the HP, which grows until the next level, and the level itself."""
        y = left.y - HP_BAR_SIZE[1] / 2 - 0.006 - XP_BAR_HEIGHT / 2
        self._panel(Vec3(left.x - 0.006, y + XP_BAR_HEIGHT / 2, 0),
                    (HP_BAR_SIZE[0] + 0.012, XP_BAR_HEIGHT + 0.006)).parent = self._life
        self._xp_fill = Entity(
            parent=self._life, model="quad", color=color.hex(GOLD_COLOR), origin=(-0.5, 0),
            position=(left.x, y, 0), scale=(0, XP_BAR_HEIGHT),
        )
        self._level_text = Text(
            parent=self._life, origin=(0.5, 0), position=(left.x - 0.022, left.y, -1), color=color.hex(GOLD_COLOR),
            font=TITLE_FONT,
        )
        self._level_back = Entity(
            parent=self._life, model="quad", color=color.rgba(0, 0, 0, 0.45), origin=(0.5, 0),
            position=(left.x - 0.012, left.y, 0),
        )
        self._level: int | None = None  # what was shown last
        self._level_news = ""
        self._news_left = 0.0  # seconds

    def _show_level(self, level: int, xp: int) -> None:
        self._news_left -= time.dt
        if level != self._level:
            if self._level is not None:
                steps = level - self._level
                self._level_news = (
                    f"{level} lygis!\n+{HP_PER_LEVEL * steps} gyvybių, +{DAMAGE_PER_LEVEL * steps} žalos"
                )
                self._news_left = LEVEL_MESSAGE_TIME
            self._level = level
            self._level_text.text = f"{level} lygis"
            self._level_back.scale = (self._level_text.width + 0.020, HP_BAR_SIZE[1] + 0.012)
        gained, needed = level_progress(xp)
        self._xp_fill.scale_x = HP_BAR_SIZE[0] * (gained / needed if needed else 1)

    def _make_boss_bar(self, middle: Vec3) -> Entity:
        """The name of the enemy and a long bar under it."""
        boss = Entity(parent=self, position=middle, enabled=False)
        width, height = BOSS_BAR_SIZE
        Entity(parent=boss, model="quad", color=color.rgba(0.05, 0.04, 0.03, 0.8), z=1,
               scale=(width + 0.012, height + 0.012))

        def fill(hex_color: str, z: float) -> Entity:
            return Entity(parent=boss, model="quad", color=color.hex(hex_color), origin=(-0.5, 0),
                          position=(-width / 2, 0, z), scale=BOSS_BAR_SIZE)

        self._boss_wound, self._boss_fill = fill("#f0d9b0", 0), fill(ENEMY_COLOR, -0.1)
        self._boss_name = Text("", parent=boss, origin=(0, 0), position=(0, 0.034, -0.2), scale=1.25, font=TITLE_FONT)
        return boss

    def _show_boss(self, unit: Unit | None) -> None:
        set_enabled(self._boss, unit is not None)
        if unit:
            self._set(self._boss_name, BOSS_NAMES[unit.kind])
            width = BOSS_BAR_SIZE[0] * unit.hp / unit.stats.max_hp
            self._boss_fill.scale_x = width
            slower = self._boss_wound.scale_x - WOUND_SPEED * time.dt
            self._boss_wound.scale_x = max(width, slower)

    def _make_food(self, left: Vec3) -> Entity:
        """The bundle from Aithra: a tied piece of cloth, and the key that eats what is inside."""
        food = Entity(parent=self, position=left)
        cloth, shade = color.rgba(0.80, 0.70, 0.52, 1), color.rgba(0.58, 0.47, 0.32, 1)
        for side in (-1, 1):  # the ends of the knot
            Entity(parent=food, model="circle", color=cloth, position=(0.03 + side * 0.009, 0.016, 0),
                   scale=(0.018, 0.009), rotation_z=side * -35)
        Entity(parent=food, model="circle", color=cloth, position=(0.03, -0.005, -0.1), scale=(0.040, 0.032))
        Entity(parent=food, model="circle", color=shade, position=(0.03, 0.010, -0.2), scale=(0.012, 0.008))
        text = Text("F: duona ir sūris", parent=food, origin=(-0.5, 0), position=(0.062, 0, -0.1))
        Entity(parent=food, model="quad", color=color.rgba(0, 0, 0, 0.45), origin=(-0.5, 0), z=1,
               scale=(text.x + text.width + 0.012, HP_BAR_SIZE[1] + 0.022))
        return food

    def _panel(self, corner: Vec3, size: tuple[float, float]) -> Entity:
        """A dark see-through background, so text is readable over sand and sea alike."""
        return Entity(
            parent=self, model="quad", color=color.rgba(0, 0, 0, 0.45),
            origin=(-0.5, 0.5), position=corner + Vec3(0, 0, 1), scale=size,
        )

    def _strip(self, label: Text) -> Entity:
        """A dark background as long as the text in the middle of the screen."""
        return Entity(
            parent=self, model="quad", color=color.rgba(0, 0, 0, 0.45),
            position=(label.x, label.y, 0), enabled=False,
        )

    @staticmethod
    def _set(label: Text, text: str, strip: Entity | None = None) -> None:
        if text == label.text:
            return
        label.text = text
        if strip:
            strip.enabled = bool(text)
            strip.scale = (label.width * label.scale_x + 0.04, label.height * label.scale_y + 0.014)
