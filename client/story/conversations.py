"""What people say. The whole story is in docs/istorija.md; here are only the words of the game.

Every line is (who, words). HERO is the player.
"""
HERO = "HERO"
AITHRA = "Aitra"

Conversation = tuple[tuple[str, str], ...]

AITHRA_FIRST_MORNING: Conversation = (
    (AITHRA, "Vėl nakvojai prie jūros. Lygiai kaip Tesėjas."),
    (HERO, "Ar jis grįš?"),
    (AITHRA, "(žiūri į bangas ir nutyla)"),
    (AITHRA, "Paimk šakes. Darbo daug."),
)

# After the first conversation she says one of these, in turn.
AITHRA_LATER: tuple[Conversation, ...] = (
    ((AITHRA, "Šakes jau turi. Darbas pats nepasidarys."),),
    (
        (HERO, "Tu vis žiūri į jūrą."),
        (AITHRA, "Kažkas juk turi ją stebėti."),
    ),
    ((AITHRA, "Toli neik. Ir nuo kranto laikykis atokiau."),),
)
