"""What people say. The whole story is in docs/istorija.md; here are only the words of the game.

Every line is (who, words). HERO is the player.
"""
from shared.quests import Stage

HERO = "HERO"
AITHRA = "Aitra"

Conversation = tuple[tuple[str, str], ...]

# What Aithra says while the morning's work is not finished: shared/quests.py explains the stages.
AITHRA_TASK: dict[Stage, Conversation] = {
    "new": (
        (AITHRA, "Vėl nakvojai prie jūros. Lygiai kaip Tesėjas."),
        (HERO, "Ar jis grįš?"),
        (AITHRA, "(žiūri į bangas ir nutyla)"),
        (AITHRA, "Darbo daug. Eik į daržą prie namelio, prirauk daržovių vakarienei."),
        (AITHRA, "Ropės, kopūstai, svogūnai. Tik pupų dar neliesk, jos žalios."),
    ),
    "picking": (
        (AITHRA, "Daržas prie namelio. Tuščias krepšys vakarienės neišvirs."),
    ),
    "picked": (
        (HERO, "Krepšys pilnas."),
        (AITHRA, "Ir nė viena ropė nenutrūkusi. Tesėjas pusę palikdavo žemėje."),
        (AITHRA, "Imk ryšulėlį: duona ir sūris. Suvalgysi, kai pritrūks jėgų."),
        (AITHRA, "O dabar šienas. Jis pievoje, už laužo. Šakės prie namelio durų."),
    ),
    "fetching": (
        (AITHRA, "Šakės prie namelio durų. Rankomis šieno nesugrėbsi."),
    ),
    "raking": (
        (AITHRA, "Šienas pats nesusigrėbs. Jis pievoje, už laužo."),
    ),
    "raked": (
        (HERO, "Šienas sugrėbtas."),
        (AITHRA, "Lygios kupetos. Tesėjas tam niekada neturėjo kantrybės."),
        (AITHRA, "Šakes pasilik. Geroms rankoms jos pravers."),
        (AITHRA, "Pailsėk. Tik nuo kranto laikykis atokiau."),
    ),
}

# When the player comes back without food.
AITHRA_FOOD: Conversation = (
    (AITHRA, "Tuščiomis keliauji? Imk duonos ir sūrio."),
    (AITHRA, "Tesėjas irgi viską suvalgydavo dar prie durų."),
)

# When there is no work, she says one of these, in turn.
AITHRA_LATER: tuple[Conversation, ...] = (
    (
        (HERO, "Tu vis žiūri į jūrą."),
        (AITHRA, "Kažkas juk turi ją stebėti."),
    ),
    ((AITHRA, "Šiandien jau padirbėjai. Rytoj vėl bus darbo."),),
    ((AITHRA, "Toli neik. Ir nuo kranto laikykis atokiau."),),
)
