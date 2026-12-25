from client.core.unit import Unit
from client.world.hay import make_hay
from shared.quests import HayQuest, can_reach_pile
from shared.units import distance
from shared.world import HAY_TILES, Tile


class HayWork:
    """The hay in the meadow and the pile that the player is working on."""

    def __init__(self) -> None:
        self.piles = make_hay()
        self.chosen: int | None = None  # the player clicked it: walk there and rake until it is done

    def refresh(self, quest: HayQuest) -> None:
        if self.chosen is not None and not quest.can_rake(self.chosen):
            self.chosen = None
        for pile, strokes in zip(self.piles, quest.strokes):
            pile.refresh(strokes)

    @staticmethod
    def pile_at(tile: Tile | None, quest: HayQuest) -> int | None:
        """The pile on this tile, if there is still work to do."""
        if tile not in HAY_TILES or not quest.can_rake(HAY_TILES.index(tile)):
            return None
        return HAY_TILES.index(tile)

    @staticmethod
    def nearest(player: Unit, quest: HayQuest) -> int | None:
        left = [pile for pile in range(len(HAY_TILES)) if quest.can_rake(pile)]
        return min(left, key=lambda pile: distance(player.tile, HAY_TILES[pile]), default=None)

    def pile_in_reach(self, player: Unit, quest: HayQuest) -> int | None:
        pile = self.nearest(player, quest)
        return pile if pile is not None and can_reach_pile(player.tile, pile) else None

    def is_ready_to_rake(self, player: Unit) -> bool:
        """The player has come to the chosen pile."""
        return self.chosen is not None and can_reach_pile(player.tile, self.chosen)
