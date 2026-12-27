"""What the player has to do now, in the words of the game."""
from shared.quests import Quest
from shared.world import HAY_TILES, VEGETABLES


def task_title(quest: Quest) -> str:
    match quest.stage:
        case "done":
            return "Užpuolimas"
        case "won":
            return "Po kovos"
        case _:
            return "Ryto darbas"


def task_text(quest: Quest, is_attacked: bool) -> str:
    """One line for the corner of the screen; empty when there is nothing to do."""
    match quest.stage:
        case "new":
            return "Pasikalbėk su Aitra prie alyvmedžio"
        case "picking":
            return f"Prirauk daržovių darže: {sum(quest.picked)} / {len(VEGETABLES)}"
        case "picked":
            return "Pasakyk Aitrai, kad krepšys pilnas"
        case "fetching":
            return "Paimk šakes prie namelio durų"
        case "raking":
            return f"Sugrėbk šieną už laužo: {quest.piles_gathered} / {len(HAY_TILES)}"
        case "raked":
            return "Grįžk pas Aitrą"
        case "done" if is_attacked:
            return "Nugalėk ciklopą"
        case "won":
            return "Pasikalbėk su Aitra"
        case _:
            return ""
