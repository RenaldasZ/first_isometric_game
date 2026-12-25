"""What the player has to do now, in the words of the game."""
from shared.quests import HayQuest
from shared.world import HAY_TILES

TITLE = "Ryto darbas"


def task_text(quest: HayQuest) -> str:
    """One line for the corner of the screen; empty when there is nothing to do."""
    match quest.stage:
        case "new":
            return "Pasikalbėk su Aitra prie alyvmedžio"
        case "fetching":
            return "Paimk šakes prie namelio durų"
        case "raking":
            return f"Sugrėbk šieną už laužo: {quest.piles_gathered} / {len(HAY_TILES)}"
        case "raked":
            return "Grįžk pas Aitrą"
        case _:
            return ""
