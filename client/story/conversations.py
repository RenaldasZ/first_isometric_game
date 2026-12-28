"""What people say. The whole story is in docs/istorija.md; here are only the words of the game.

Every line is (who, words). HERO is the player.
"""
from shared.quests import Stage

HERO = "HERO"
AITHRA = "Aitra"
CYCLOPS = "Ciklopas"
HERACLES = "Heraklis"
STRANGER = "Nepažįstamasis"  # Heracles, until the player understands who he is

Conversation = tuple[tuple[str, str], ...]

# The end of what she says about the gift.
_NEWS_FROM_SOUTH: Conversation = (
    (AITHRA, "Ir saugokis pietų. Ten atklydo senas šernas. Jo bijo net kiti šernai."),
    (HERO, "Vadinasi, ten ir išmoksiu."),
)

# What Aithra says at every stage of the story: shared/quests.py explains the stages.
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
    "done": (
        (AITHRA, "Girdi? Žuvėdros nutilo. Negerai."),
    ),
    "won": (
        (HERO, "Jis sakė, kad kvepiu jūra."),
        (AITHRA, "(ilgai tyli)"),
        (AITHRA, "Aš nesu tavo motina. Tave atnešė banga. Tave ir visus kitus."),
        (HERO, "O tėvas?"),
        (AITHRA, "Jis jums visiems tas pats. Daugiau pasakys akmuo, ne aš."),
        (HERO, "O jei akmens nepakelsiu?"),
        (AITHRA, "Tada liksi čia, su manimi. Kiekvieną vakarą meldžiu, kad nepakeltum."),
        (AITHRA, "Jis guli salos vakaruose. Eik, jei jau nusprendei."),
    ),
    "told": (
        (AITHRA, "Akmuo salos vakaruose. Jis niekur nedings. Kaip ir tavo klausimai."),
    ),
    "tried": (
        (HERO, "Akmuo nė nekrustelėjo."),
        (AITHRA, "Tesėjui irgi. Pirmąkart jis grįžo piktas ir atsigulė be vakarienės."),
        (HERO, "Tai kaip jis jį pakėlė?"),
        (AITHRA, "Kovojo. Krito ir vėl kėlėsi. O akmuo laukė."),
        (AITHRA, "Kai sustiprėsi, pajudės. Tik neskubėk. Man ramiau, kol jis guli."),
        (AITHRA, "Ir dar. Pietų pievose atsirado šernai. Čia jų niekada nebuvo."),
        (HERO, "Tai iš kur jie?"),
        (AITHRA, "Kažkas atsiuntė. Kai šernas kasa koja žemę, trauk į šoną."),
    ),
    "lifted": (
        (HERO, "Akmuo pakilo."),
        (AITHRA, "(ilgai žiūri į ginklą tavo rankoje)"),
        (AITHRA, "Tesėjui tėvas paliko kardą. Tau – ką kita. Vadinasi, jis tave pažįsta."),
        (HERO, "Po akmeniu įrašas. Tesėjas išplaukė į Kretą."),
        (AITHRA, "Žinau. Kas vakarą ieškau jo burės."),
        (AITHRA, "Dabar ir tu galėsi išplaukti. Tik ne šiandien. Pirma išmok šitą laikyti."),
        *_NEWS_FROM_SOUTH,
    ),
    "gifted": (
        (AITHRA, "Pietuose tylu. Šernai traukiasi nuo to senojo."),
        (AITHRA, "Jis puls ne kartą, o tris iš eilės. Smok tada, kai susvyruos."),
        (HERO, "O jei jam teks blogai?"),
        (AITHRA, "Sužviegs, ir atbėgs kiti. Laikyk akis atmerktas."),
    ),
    "proved": (
        (HERO, "Senasis šernas krito. Ant kaklo jis turėjo antkaklį."),
        (AITHRA, "Antkaklį? Laukinis šernas?"),
        (HERO, "Bronzinį. O ant jo – ieties ženklas."),
        (AITHRA, "(išbąla ir pažiūri į dangų)"),
        (HERO, "Tu žinai, kieno jis."),
        (AITHRA, "Žinau. Bet vardo nesakysiu. Kas jį ištaria, tą jis išgirsta."),
        (AITHRA, "Šiąnakt nemiegok prie jūros. Būk arčiau namų."),
    ),
}

# The same as "lifted", for someone who got two swords: Theseus also got a sword, so that is not "something else".
AITHRA_SEES_SWORDS: Conversation = (
    (HERO, "Akmuo pakilo."),
    (AITHRA, "(ilgai žiūri į kardus tavo rankose)"),
    (AITHRA, "Tesėjui tėvas paliko vieną kardą. Tau – du. Vadinasi, jis tave pažįsta."),
    (HERO, "Po akmeniu įrašas. Tesėjas išplaukė į Kretą."),
    (AITHRA, "Žinau. Kas vakarą ieškau jo burės."),
    (AITHRA, "Dabar ir tu galėsi išplaukti. Tik ne šiandien. Pirma išmok juos laikyti."),
    *_NEWS_FROM_SOUTH,
)

BOAR_LEADER = "Šernų vadas"  # over his HP
COLLAR_FOUND: Conversation = (
    ("Antkaklis", "(sena bronza, giliai įsirėžusi į kailį. Ant jos iškalta ietis)"),
    (HERO, "Grandinė nutraukta. Kažkas jį laikė pririštą."),
    (HERO, "Ir paleido būtent čia. Reikia pasakyti Aitrai."),
)

# Carved under the heavy stone.
UNDER_THE_STONE: Conversation = (
    ("Įrašas po akmeniu", "„Plaukiu į Kretą. Neikit paskui mane. T.“"),
    (HERO, "Tesėjau... Tai štai kur tu."),
    (HERO, "O čia palikta man. Lyg kas būtų žinojęs mano ranką."),
)

# While a cyclops is on the island.
AITHRA_AFRAID: Conversation = (
    (AITHRA, "Ne dabar! Bėk, slėpkis!"),
)
CYCLOPS_COMES: Conversation = (
    (AITHRA, "Bėkit visi! Čia ne jūsų kova!"),
    (HERO, "O kieno? Tesėjo čia nėra."),
)
CYCLOPS_CALLED: Conversation = (
    (AITHRA, "Kas pūtė į kriauklę? Slėpkitės, jis vėl ateina!"),
)
CYCLOPS_FALLS: Conversation = (
    (CYCLOPS, "(pauosto orą)"),
    (CYCLOPS, "Jūra... Jūs visi kvepiat jūra. Jis sakė, kad jūsų čia bus daug."),
    (HERO, "Kas – jis?"),
    (CYCLOPS, "(nebeatsako)"),
)

# The wave stops by the campfire. Nobody is there, only the water.
SEA_SPEAKS: Conversation = (("Balsas iš bangų", "Dar vienas."),)

# When the player comes back without food.
AITHRA_FOOD: Conversation = (
    (AITHRA, "Tuščiomis keliauji? Imk duonos ir sūrio."),
    (AITHRA, "Tesėjas irgi viską suvalgydavo dar prie durų."),
)

# After she has recognized the sign on the collar, while it is dark.
AITHRA_NIGHT: tuple[Conversation, ...] = (
    (
        (HERO, "Tu nemiegi?"),
        (AITHRA, "Klausausi jūros."),
        (AITHRA, "Šiąnakt ji per tyli."),
    ),
    (
        (HERO, "Pasėdėsiu prie laužo."),
        (AITHRA, "Pasėdėk. Prie ugnies naktis trumpesnė."),
    ),
    ((AITHRA, "Pailsėk. Šiandien padarei daugiau, nei drįsčiau prašyti."),),
)

# When the player comes back from the forest.
AITHRA_RETURNED: tuple[Conversation, ...] = (
    (
        (AITHRA, "Tu čia! Visą naktį ieškojau krante."),
        (HERO, "Banga mane nunešė. Bet aš grįžau."),
        (AITHRA, "Matau valtį. Vadinasi, dar išplauksi."),
    ),
    (
        (HERO, "Girdėjau balsą iš bangų."),
        (AITHRA, "(ilgai tyli)"),
        (AITHRA, "Tesėjas jį irgi girdėjo. Naktį prieš išplaukdamas."),
    ),
)

# In the clearing of the forest.
HERACLES_MEETS: Conversation = (
    (STRANGER, "Girdžiu tave nuo pat tilto. Šernai vaikšto tyliau."),
    (HERO, "Tas kailis... Čia juk liūtas?"),
    (STRANGER, "Nemėjos. Strėlės nuo jo atšokdavo, tai teko plikomis rankomis."),
    (HERO, "Tu Heraklis!"),
    (HERACLES, "(atsiremia į vėzdą) Taip mane vadina. O tu iš salos, kur guli tas akmuo."),
    (HERO, "Iš kur žinai?"),
    (HERACLES, "Iš ginklo. Tesėjas irgi atėjo pas mane su tuo, ką rado po juo."),
    (HERACLES, "Kautis jį mokiau čia pat, šitoje laukymėje."),
    (HERO, "Jis išplaukė į Kretą. Noriu jį surasti."),
    (HERACLES, "Kretoje vien noro neužteks. Parodyk, kaip laikai ginklą."),
    (HERACLES, "(ilgai žiūri) Kaip šakes."),
    (HERO, "Iki šiol ir buvo šakės."),
    (HERACLES, "Nieko. Tesėjas pirmą dieną užsimetė kardą sau ant kojos."),
    (HERACLES, "Pailsėk po kelionės. Paskui išmokysiu smogti taip, kad girdėtų visas miškas."),
)

# When the player already knows him, he says one of these, in turn.
HERACLES_LATER: tuple[Conversation, ...] = (
    (
        (HERO, "Kada pradėsim?"),
        (HERACLES, "Kai nustosi klausinėti, kada pradėsim."),
    ),
    (
        (HERO, "Koks buvo Tesėjas?"),
        (HERACLES, "Užsispyręs. Krisdavo ir keldavosi, kol pavargdavau aš."),
    ),
    (
        (HERO, "Ar tas kailis nesunkus?"),
        (HERACLES, "Sunkus. Užtat niekas nesiginčija."),
    ),
    (
        (HERO, "Ką veiki šitame miške?"),
        (HERACLES, "(įsiklauso)"),
        (HERACLES, "Naktimis čia vaikšto kažkas didelis. Laukiu, kol prieis arčiau."),
    ),
)

CHAPTER_ENDS = ("Jūra tave atnešė. Jūra tave ir pasiėmė.", "Pirmojo skyriaus pabaiga")

# When there is no work, she says one of these, in turn.
AITHRA_LATER: tuple[Conversation, ...] = (
    (
        (HERO, "Kas galėjo atsiųsti šernus?"),
        (AITHRA, "(pažiūri į dangų, ne į jūrą)"),
        (AITHRA, "Jie bėga tik tiesiai. Trauk į šoną ir smok, kol apsvaigę."),
    ),
    (
        (HERO, "Kieno ta kriauklė ant kranto?"),
        (AITHRA, "Jūros. Papūsk, ir ji atsilieps. Tik nežinia kuo."),
    ),
    (
        (HERO, "Tu vis žiūri į jūrą."),
        (AITHRA, "Kažkas juk turi ją stebėti."),
    ),
    ((AITHRA, "Pailsėk. Šiandien padarei daugiau, nei drįsčiau prašyti."),),
    ((AITHRA, "Toli neik. Ir nuo kranto laikykis atokiau."),),
)
