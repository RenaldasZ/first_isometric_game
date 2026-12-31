from ursina import Entity, Text, Vec3, camera, color, time, window

from client.config import ENEMY_COLOR, GOLD_COLOR, HP_COLOR
from client.core.state import GameState
from client.core.unit import Unit
from client.story.conversations import BOAR_LEADER, CYCLOPS, LYCAON, MINOTAUR, POLYPHEMUS
from client.story.tasks import task_text, task_title
from client.ui.frames import GOLD, Bar, Frame
from client.ui.lettering import TITLE_FONT, shrink_to_fit
from client.ui.skill_slots import SkillSlots
from client.world.cleanup import set_enabled
from shared.levels import DAMAGE_PER_LEVEL, HP_PER_LEVEL, level_progress
from shared.quests import Quest

HP_BAR_SIZE = (0.5, 0.035)
XP_BAR_HEIGHT = 0.008
MEDAL_SIZE = 0.078  # the round thing with the level
HELP_TIME = 45.0  # seconds; later the player knows the keys
LEVEL_MESSAGE_TIME = 4.0  # seconds
TASK_HEIGHT = 0.088
BOSS_BAR_SIZE = (0.62, 0.022)
BOSS_NAMES = {"cyclops": CYCLOPS, "boar_leader": BOAR_LEADER, "lycaon": LYCAON, "polyphemus": POLYPHEMUS, "minotaur": MINOTAUR}
WOUND_SPEED = 0.3  # how fast the pale part of that bar follows the red one, screen heights per second
HELP = (
    "WASD: eiti     Pelė: eiti, pulti, kalbėtis     Tarpas: pulti     "
    "E: kalbėtis, imti, dirbti     Enter: rašyti     Ratukas: priartinti     M: garsas     Alt+Enter: visas ekranas     H: slėpti"
)


class Hud(Entity):
    """What is always on the screen during the game. It fits the shape of the window it was made for."""

    def __init__(self, help_left: float = HELP_TIME) -> None:
        """help_left: for how many seconds the keys are still shown."""
        super().__init__(parent=camera.ui)
        self.help_left = help_left
        self.aspect_ratio = window.aspect_ratio
        top = window.top_left + Vec3(0.02, -0.02, 0)
        self._status = Text(parent=self, position=top + Vec3(0.016, -0.010, 0))
        self._status_back = Frame(self, (0.1, 0.046), top + Vec3(0, 0, 1), (-0.5, 0.5), enabled=False)

        corner = window.top_right + Vec3(-0.02, -0.02, 0)
        self._task_panel = Frame(self, (0.3, TASK_HEIGHT), corner + Vec3(0, 0, 1), (0.5, 0.5))
        self._task_title = Text(parent=self, y=corner.y - 0.013, color=color.hex(GOLD_COLOR), scale=0.9, font=TITLE_FONT)
        self._task = Text(parent=self, y=corner.y - 0.046, scale=1.05)

        bottom = window.bottom_left + Vec3(0.02, 0.065, 0)
        self._help = Entity(parent=self)
        text = Text(HELP, parent=self._help, position=bottom + Vec3(0.014, -0.008, 0))
        shrink_to_fit(text, window.aspect_ratio - 0.068)
        Frame(self._help, (text.width * text.scale_x + 0.028, 0.045), bottom + Vec3(0, 0, 1), (-0.5, 0.5))
        self._short_help = Text("H: klavišai", parent=self, position=window.bottom_right + Vec3(-0.02, 0.022, 0), origin=(0.5, 0), scale=0.8, color=color.rgba(1, 1, 1, 0.65))

        left = Vec3(-HP_BAR_SIZE[0] / 2, -0.37, 0)
        self._life = Entity(parent=self)  # everything about HP
        low = -0.0065  # of the frame, compared with the middle of the HP: the line of experience is in it too
        Frame(self._life, (HP_BAR_SIZE[0] + 0.016, HP_BAR_SIZE[1] + XP_BAR_HEIGHT + 0.019), Vec3(0, left.y + low, 1))
        self._hp_bar = Bar(self._life, HP_BAR_SIZE, color.hex(HP_COLOR), Vec3(0, left.y, 0), notches=4)
        self._hp_before = 1.0  # what the pale part of the bar shows
        self._hp_text = Text(
            parent=self._life, origin=(0, 0), position=(0, left.y, -1), scale=0.9, font=TITLE_FONT
        )
        self._make_level(left)
        self.skills = SkillSlots(self._life, Vec3(left.x - MEDAL_SIZE - 0.022, left.y - 0.004, 0))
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
        self._fit_task()
        others = f"Žaidėjų čia: {state.player_count}" if state.player_count > 1 else ""  # who is alone knows it
        self._show_status(others if is_connected else "Jungiamasi prie serverio...")
        self._show_help(is_talking)
        player = state.player
        if player:
            share = player.hp / player.stats.max_hp
            self._hp_before = max(share, self._hp_before - WOUND_SPEED * time.dt)
            self._hp_bar.show_share(share if player.is_alive else 0, self._hp_before)
            self._set(self._hp_text, f"HP {player.hp} / {player.stats.max_hp}")
            self._show_level(player.level, state.xp)
            news = self._level_news if self._news_left > 0 else ""
            self._set(self._message, news if player.is_alive else "Žuvai! Tuoj atgimsi...", self._message_back)

    def announce(self, news: str) -> None:
        """Big words in the middle for a moment."""
        self._level_news, self._news_left = news, LEVEL_MESSAGE_TIME

    def switch_help(self) -> None:
        """Show the keys, or hide them."""
        self.help_left = 0.0 if self.help_left > 0 else HELP_TIME

    def _show_help(self, is_talking: bool) -> None:
        self.help_left = max(self.help_left - time.dt, 0.0)
        set_enabled(self._help, self.help_left > 0 and not is_talking)
        set_enabled(self._short_help, self.help_left <= 0 and not is_talking)

    def _show_status(self, text: str) -> None:
        if text != self._status.text:
            self._status.text = text
            self._status_back.enabled = bool(text)
            self._status_back.resize((self._status.width + 0.032, 0.046))

    def _fit_task(self) -> None:
        """The panel is only as wide as its words."""
        words = self._task_title.text, self._task.text
        if words != self._fitted:
            self._fitted = words
            width = max(label.width * label.scale_x for label in (self._task_title, self._task)) + 0.036
            self._task_panel.resize((width, TASK_HEIGHT))
            self._task_title.x = self._task.x = window.right.x - 0.02 - width + 0.018

    def _make_level(self, left: Vec3) -> None:
        """A thin golden line under the HP, which grows until the next level, and the level itself."""
        self._fitted = ("", "")
        self._xp_bar = Bar(self._life, (HP_BAR_SIZE[0], XP_BAR_HEIGHT), GOLD, Vec3(0, left.y - HP_BAR_SIZE[1] / 2 - 0.005 - XP_BAR_HEIGHT / 2, 0))
        middle = Vec3(left.x - 0.012 - MEDAL_SIZE / 2, left.y - 0.004, 0)
        medal = Frame(self._life, (MEDAL_SIZE, MEDAL_SIZE), middle, line_color=GOLD, line=0.003, roundness=MEDAL_SIZE)
        medal.resize((MEDAL_SIZE, MEDAL_SIZE), MEDAL_SIZE)
        self._level_text = Text(parent=self._life, origin=(0, 0), position=middle + Vec3(0, 0.008, -1), color=GOLD, scale=1.5, font=TITLE_FONT)
        Text("lygis", parent=self._life, origin=(0, 0), position=middle + Vec3(0, -0.019, -1), scale=0.62, font=TITLE_FONT)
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
            self._level_text.text = str(level)
        gained, needed = level_progress(xp)
        self._xp_bar.show_share(gained / needed if needed else 1)

    def _make_boss_bar(self, middle: Vec3) -> Entity:
        """The name of the enemy and a long bar under it."""
        boss = Entity(parent=self, position=middle, enabled=False)
        width, height = BOSS_BAR_SIZE
        Frame(boss, (width + 0.016, height + 0.016), Vec3(0, 0, 1), line_color=GOLD)
        self._boss_bar = Bar(boss, BOSS_BAR_SIZE, color.hex(ENEMY_COLOR), notches=10)
        self._boss_before = 1.0
        self._boss_name = Text("", parent=boss, origin=(0, 0), position=(0, 0.034, -0.2), scale=1.25, font=TITLE_FONT)
        return boss

    def _show_boss(self, unit: Unit | None) -> None:
        set_enabled(self._boss, unit is not None)
        if unit:
            self._set(self._boss_name, BOSS_NAMES[unit.kind])
            share = unit.hp / unit.stats.max_hp
            self._boss_before = max(share, self._boss_before - WOUND_SPEED * time.dt)
            self._boss_bar.show_share(share, self._boss_before)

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
        Frame(food, (text.x + text.width + 0.016, HP_BAR_SIZE[1] + 0.022), Vec3(0, 0, 1), (-0.5, 0))
        return food

    def _strip(self, label: Text) -> Frame:
        """A dark background as long as the text in the middle of the screen."""
        return Frame(self, (0.1, 0.04), Vec3(label.x, label.y, 0), enabled=False)

    @staticmethod
    def _set(label: Text, text: str, strip: Frame | None = None) -> None:
        if text == label.text:
            return
        label.text = text
        if strip:
            strip.enabled = bool(text)
            strip.resize((label.width * label.scale_x + 0.05, label.height * label.scale_y + 0.018))
