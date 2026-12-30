"""What people say. The whole story is in docs/istorija.md; here are only the words of the game.

Every line is (who, words). HERO is the player.
"""
from shared.quests import Stage
from shared.units import Weapon

HERO = "HERO"
AITHRA = "Aitra"
CYCLOPS = "Ciklopas"
HERACLES = "Heraklis"
ICARUS = "Ikaras"
POLYPHEMUS = "Polifemas"
MINOS = "Minas"
ARIADNE = "Ariadnė"
DAEDALUS = "Dedalas"
THESEUS = "Tesėjas"
MINOTAUR = "Minotauras"
AMPHITRITE = "Amfitritė"
POSEIDON = "Poseidonas"
VOICE = "Balsas"  # of Polyphemus, until he says who he is
STRANGER = "Nepažįstamasis"  # Heracles or Icarus, until they say who they are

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

BOAR_LEADER, LYCAON = "Šernų vadas", "Likaonas"  # over their HP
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
    (HERACLES, "Kai būsi pasiruošęs, ateik. Išmokysiu smogti taip, kad girdėtų visas miškas."),
)

# The lesson. Every weapon has its own two blows, see shared/skills.py.
HERACLES_TEACHES: dict[Weapon, Conversation] = {
    "trident": (
        (HERO, "Išmokyk mane."),
        (HERACLES, "Trišakis. Ilgas ginklas, o tu juo baksnoji lyg į šieną."),
        (HERACLES, "Pirmas smūgis: žengi iš visos kojos, ir dantys pasiekia tą, kuris jaučiasi saugus. Klavišas Q."),
        (HERACLES, "Antras: suki kotą plačiai, nuo dešinės iki kairės. Kas stovi priešais, tas atsigula. Klavišas R."),
        (HERO, "Kaip dalgiu."),
        (HERACLES, "Kaip dalgiu. Matai stulpą? Po tris kartus kiekvienu."),
    ),
    "axe": (
        (HERO, "Išmokyk mane."),
        (HERACLES, "Geras kirvis. O tu juo skaldai malkas."),
        (HERACLES, "Pirmas smūgis: kirsk ne žemyn, o aplink save. Vienas mostas, keli priešai. Klavišas Q."),
        (HERACLES, "Antras: užsimok iš už nugaros ir trenk į žemę visu svoriu. Klavišas R."),
        (HERO, "O jei nepataikysiu?"),
        (HERACLES, "Žemė didelė. Matai stulpą? Po tris kartus kiekvienu."),
    ),
    "swords": (
        (HERO, "Išmokyk mane."),
        (HERACLES, "Du kalavijai, o kerti vis vienu. Kam tada nešiojiesi antrą?"),
        (HERACLES, "Pirmas smūgis: abu iš karto, kryžmai, ir tuoj pat atgal. Klavišas Q."),
        (HERACLES, "Antras: ištiesk rankas ir apsisuk ant vienos kojos. Klavišas R."),
        (HERO, "Man susisuks galva."),
        (HERACLES, "Priešams labiau. Matai stulpą? Po tris kartus kiekvienu."),
    ),
}
HERACLES_WAITS: Conversation = (
    (HERACLES, "Stulpas dar stovi. Q ir R, po tris kartus. Tarp smūgių atsikvėpk."),
)
HERACLES_PRAISES: Conversation = (
    (HERO, "Po tris kartus."),
    (HERACLES, "(apžiūri stulpą) Šitas matė Tesėją. Dabar turi ir tavo randų."),
    (HERO, "Vadinasi, moku?"),
    (HERACLES, "Moki smogti. Kada smogti, išmokys tie, kurie smogia atgal."),
)

HERACLES_ON_WOLVES: Conversation = (
    (HERO, "Kas ten kaukia?"),
    (HERACLES, "Likaono gauja. Kadaise jis buvo karalius."),
    (HERO, "O dabar?"),
    (HERACLES, "Dabar alkanas. Vienas vilkas tavęs bijo. Keturi – ne."),
    (HERACLES, "Neleisk jiems tavęs apsupti. Kai vienas pritupia, trauk į šoną ir smok."),
    (HERO, "Kur juos rasti?"),
    (HERACLES, "(mosteli vėzdu) Iš laukymės eina du takai. Eik ne tuo, kur guli medis, o kitu, tolyn nuo tilto."),
)
HERACLES_HUNT_WAITS: Conversation = (
    (HERACLES, "Takas tolyn nuo tilto. Ne tas, kur guli medis. Jei bus per sunku, bėk čia, taip toli jie nesiveja."),
)
HERACLES_AFTER_HUNT: Conversation = (
    (HERO, "Keturi. Daugiau nekaukia."),
    (HERACLES, "Ar buvo tarp jų žilas?"),
    (HERO, "Nebuvo."),
    (HERACLES, "(ilgai žiūri į miško gilumą) Tada pailsėk. Ir ginklo toli nedėk."),
)
HERACLES_AFTER_LYCAON: Conversation = (
    (HERO, "Buvo ir žilas."),
    (HERACLES, "(apžiūri tave nuo galvos iki kojų) Likaonas. O tu stovi ant savo kojų. Gerai."),
    (HERO, "Jo akys žmogaus."),
    (HERACLES, "Karaliaus. Dzeusas jas paliko, kad matytų, kuo tapo."),
    (HERO, "Kai atsigulė, į mane nė nepažiūrėjo. Žiūrėjo į miško gilumą."),
    (HERACLES, "Piktai?"),
    (HERO, "Ne. Kaip tas, kuris bijo grįžti namo."),
    (HERO, "Jie ne medžiojo. Jie bėgo."),
    (HERACLES, "(ilgai tyli) Nuo to, kas vaikšto naktimis."),
    (HERO, "Tu jį matei?"),
    (HERACLES, "Tik pėdą. Atsiguliau į ją, ir dar liko vietos."),
    (HERO, "Tai kaip jį rasti?"),
    (HERACLES, "Ne iš čia. Pro tokius medžius nieko nematyti. Reikia akių aukščiau."),
)

# When the player already knows him, he says one of these, in turn.
HERACLES_LATER: tuple[Conversation, ...] = (
    (
        (HERO, "Ar yra trečias smūgis?"),
        (HERACLES, "Yra. Vadinasi bėgti. Kartais jis geriausias."),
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

ICARUS_MEETS: Conversation = (
    (STRANGER, "Matei? Sakyk, kad matei!"),
    (HERO, "Kaip nukritai?"),
    (STRANGER, "Kaip skridau! (pagalvoja) Nukritau tik gale."),
    (HERO, "Kas tu?"),
    (ICARUS, "Ikaras. O čia sparnai. Buvo."),
    (HERO, "Kam tau sparnai?"),
    (ICARUS, "Kretoje liko mano tėvas. Karalius Minas jo neišleidžia, nes jis pastatė labirintą."),
    (HERO, "Į Kretą išplaukė ir mano brolis. Tesėjas."),
    (ICARUS, "(nustoja šypsotis) Ar jis atsargus?"),
    (HERO, "Užsispyręs."),
    (ICARUS, "Tada jis jau viduje."),
    (HERO, "O iš viršaus pamatytum, kas čia vaikšto naktimis?"),
    (ICARUS, "Pamatyčiau. Kaip manai, kodėl miegu medyje? Tik reikia plunksnų ir vaško."),
    (ICARUS, "Plunksnų rasi prie upelio, ten ilsisi gervės."),
)

ICARUS_WAITS: Conversation = ((ICARUS, "Plunksnų rasi prie upelio, ten ilsisi gervės."),)

ICARUS_GETS_FEATHERS: Conversation = (
    (HERO, "Penkios. Daugiau nebuvo."),
    (ICARUS, "(pasuka plunksną prieš saulę) Gervės. Jos perskrenda jūrą."),
    (HERO, "Tai jau skrisi?"),
    (ICARUS, "Dar reikia vaško. Be jo čia tik pagalvė."),
    (ICARUS, "Vaškas – drevėje, prie vilkų tako."),
    (HERO, "O bitės?"),
    (ICARUS, "Bitės irgi ten. Bėk prie upelio, vandens jos nemėgsta."),
)

ICARUS_WAITS_FOR_WAX: Conversation = (
    (ICARUS, "Vaškas – drevėje, prie vilkų tako. Bitės irgi ten."),
    (ICARUS, "Bėk prie upelio, vandens jos nemėgsta."),
)

ICARUS_GETS_WAX: Conversation = (
    (HERO, "Štai vaškas. Bitės prašė perduoti linkėjimų."),
    (ICARUS, "(pauosto) Medumi kvepia. Bus geri sparnai."),
    (HERO, "Kada skrisi?"),
    (ICARUS, "Kai sulips. Vaškas nemėgsta skubos."),
)

ICARUS_WAITS_FOR_WINGS: tuple[Conversation, ...] = (
    ((ICARUS, "Dar lipa. Pirštais neliesk."),),
    ((ICARUS, "(papučia ant vaško) Tuoj."),),
)

ICARUS_FLIES: Conversation = (
    (ICARUS, "Tėvas sakė: per žemai neskrisk, sušlapsi. Per aukštai neskrisk, saulė ištirpdys vašką."),
    (HERO, "O tu?"),
    (ICARUS, "O aš tik pažiūrėsiu."),
)

ICARUS_HAS_SEEN: Conversation = (
    (ICARUS, "Mačiau! Jūrą! Visą!"),
    (HERO, "Ikarai. O mišką?"),
    (ICARUS, "Ai, taip. Tako gale yra ola. Prie jos ganosi avys, kiekviena kaip jautis."),
    (HERO, "Kas jas gano?"),
    (ICARUS, "Nemačiau. Bet olos durys – akmuo, didesnis už laivą. Ir kažkas jį nustumia."),
)

ICARUS_IN_BUSH: tuple[Conversation, ...] = (
    ((ICARUS, "Krūmas visai patogus. Dar pagulėsiu."),),
    (
        (HERO, "Ar skaudėjo?"),
        (ICARUS, "Skristi? Nė kiek."),
    ),
)

# To those who have been let go before.
POLYPHEMUS_LETS_GO_AGAIN: Conversation = ((POLYPHEMUS, "Eik. Ir uždaryk vartelius. Avys išbėgios."),)

# He waits by the boat.
ICARUS_SAILS: Conversation = (
    (ICARUS, "Tai kas ten ganė avis?"),
    (HERO, "Mano brolis."),
    (ICARUS, "(ilgai žiūri į kailį) Didelė jūsų šeima."),
    (HERO, "Plauki su manimi į Kretą?"),
    (ICARUS, "Plaukti? (pažiūri į sparnus) Na gerai. Šįkart."),
)

ICARUS_BY_BOAT: tuple[Conversation, ...] = (((ICARUS, "Jūra neskuba. Ir mes ne."),),)

# On the shore of Crete.
ICARUS_ON_CRETE: Conversation = (
    (ICARUS, "Toliau be manęs. Mano veidą čia žino."),
    (HERO, "Ką padarei?"),
    (ICARUS, "Išėjau neatsiklausęs. Rask mano tėvą. Jis ten, kur kas nors kala."),
)

ICARUS_WAITS_ON_CRETE: tuple[Conversation, ...] = (
    ((ICARUS, "Aš palauksiu čia. Jūra bent jau nieko neklausinėja."),),
    ((ICARUS, "Klausyk plaktuko. Kur kala, ten ir jis."),),
)

# In the throne hall. After the first part he throws his ring into the sea.
MINOS_MEETS: Conversation = (
    (MINOS, "Ko ieškai?"),
    (HERO, "Brolio. Tesėjo."),
    (MINOS, "O tėvas, žinoma, Poseidonas. (atsidūsta) Dar vienas."),
    (HERO, "Tai tiesa."),
    (MINOS, "Jis sakė tą patį."),
)

MINOS_SENDS: Conversation = ((MINOS, "Tėvas padės surasti."),)

MINOS_WAITS: tuple[Conversation, ...] = (
    ((MINOS, "Žiedas jūroje. Durys ten pat, kur buvo."),),
    ((MINOS, "Dar čia? Tavo brolis bent jau nedelsė."),),
)

# When the player has brought the ring back. He has already turned it in his fingers for a long time.
MINOS_ALLOWS: Conversation = (
    (MINOS, "Šlapias."),
    (HERO, "Kur mano brolis?"),
    (MINOS, "Labirinte. Įeik. Išeiti niekam nedraudžiu."),
)

MINOS_RESTS: tuple[Conversation, ...] = (
    ((MINOS, "Eik per kiemą. Durys dešinėje."),),
    ((MINOS, "Labirinto niekas nerakina. Nėra reikalo."),),
    ((MINOS, "Tu vis dar čia. Tavo brolis ten."),),
)

# In the yard where people leap over bulls. A picture of it is on the wall behind her.
ARIADNE_MEETS: Conversation = (
    (ARIADNE, "Labirintas ne čia. Čia tik kiemas."),
    (HERO, "O tu kas?"),
    (ARIADNE, "Ariadnė. Karalius – mano tėvas."),
    (HERO, "(žiūri į sieną) Kas ten nupiešta?"),
    (ARIADNE, "Šuolis per jautį. Nebėk nuo jo. Bėk į jį."),
    (HERO, "Kas tai sugalvojo?"),
    (ARIADNE, "Kažkas, kas nespėjo pabėgti."),
)

# After three leaps, when she has tossed the ball of thread to the player.
ARIADNE_GIVES: Conversation = (
    (ARIADNE, "Pririšk prie durų. Siūlą sugalvojo tas, kuris pastatė sienas."),
    (HERO, "Kodėl man padedi?"),
    (ARIADNE, "Ten ir mano brolis."),
    (HERO, "Kur?"),
    (ARIADNE, "Visi jį vadina Minotauru. Jo vardas Asterijas."),
    (ARIADNE, "Jis niekada nematė žvaigždžių."),
)

# While the player learns to leap.
ARIADNE_TEACHES: tuple[Conversation, ...] = (
    ((ARIADNE, "Žiūrėk jam į ragus, ne į kojas."),),
    ((ARIADNE, "Šoksi per anksti, nukrisi po kojomis. Per vėlai, pakels jis."),),
    ((ARIADNE, "Ginklas liko prie durų. Jaučiui jis nerūpi."),),
)

ARIADNE_WAITS: tuple[Conversation, ...] = (
    ((ARIADNE, "Šitą kiemą Dedalas klojo man šokti. Smėlį užpylė jau tėvas."),),
    ((ARIADNE, "Tėvas čia neateina. Jam nepatinka, kai kas nors peršoka."),),
)

# Through the grate of the labyrinth. At the last words he lowers his head.
DAEDALUS_MEETS: Conversation = (
    (HERO, "Tu Dedalas? Ikaras laukia krante."),
    (DAEDALUS, "Sveikas?"),
    (HERO, "Sveikas. Turi sparnus."),
    (DAEDALUS, "Iš ko?"),
    (HERO, "Iš plunksnų ir vaško."),
    (DAEDALUS, "Tada paskubėk."),
)

DAEDALUS_WAITS: tuple[Conversation, ...] = (
    ((DAEDALUS, "Šias sienas stačiau pats. Ir pats vos radau kelią atgal."),),
    ((DAEDALUS, "Negaišk. Vaškas nemėgsta saulės."),),
)

# In the deepest room of the labyrinth.
THESEUS_MEETS: Conversation = (
    (THESEUS, "Rašiau juk – neikit paskui mane."),
    (HERO, "Tai reikėjo nerašyti, kur plauki."),
    (THESEUS, "Kaip mama?"),
    (HERO, "Sako, pusę ropių palikdavai žemėje."),
    (THESEUS, "Ji tau pasakė, kieno mes?"),
    (HERO, "Ne. Pasakė ciklopas."),
    (THESEUS, "Aš turiu du tėvus. Vienas paliko kardą, kitas – jūrą. O čia nepadėjo nė vienas."),
)
THESEUS_LAUGHS_AT = 2  # which line: he laughs, and then holds his leg

THESEUS_WAITS: tuple[Conversation, ...] = (
    ((THESEUS, "Su tokia koja toli nenueisiu."),),
    ((THESEUS, "Klausykis. Pirma jį išgirsi, tik paskui pamatysi."),),
)

# The player comes back from the hall.
THESEUS_LISTENS: Conversation = (
    (THESEUS, "Girdėjau jį. Paskui nebegirdėjau."),
    (HERO, "Jo vardas Asterijas. Viršuj jau žvaigždės."),
    (THESEUS, "(patyli) Padėk atsistoti."),
    (HERO, "O jie?"),
    (THESEUS, "Eis paskui siūlą. Kaip ir aš."),
)

# Before the palace. Everybody calls the name of the wrong brother or sister.
THESEUS_CHEERED: Conversation = (
    (THESEUS, "Ne aš! Klausykit, tai ne aš!"),
    (HERO, "Jie negirdi."),
    (THESEUS, "Aš žinosiu."),
    (HERO, "Užteks."),
)
THESEUS_AFTER: tuple[Conversation, ...] = (
    ((THESEUS, "Ten Ariadnė. Stovi viena."),),
    ((THESEUS, "Rėks iki vakaro. Paskui paklaus, kur vynas."),),
)

# By his ship.
THESEUS_SAILS: Conversation = (
    (THESEUS, "Vežu juos namo. Visus keturiolika."),
    (THESEUS, "Burės juodos. Priminkit man jas pakeisti."),
)
THESEUS_LEAVES: tuple[Conversation, ...] = (
    ((THESEUS, "Tavo valtis ten, prie akmenų. Geros jūros."),),
    ((THESEUS, "Kažką turėjau padaryti. Nesvarbu, prisiminsiu."),),
)

ARIADNE_ASKS: Conversation = (
    (ARIADNE, "Ar jis..."),
    (HERO, "Matė žvaigždes."),
)
ARIADNE_BUSY: tuple[Conversation, ...] = (
    ((ARIADNE, "(žiūri į minią) Pirma eik pas brolį. Jis tavęs ieško."),),
)
ARIADNE_ALONE: tuple[Conversation, ...] = (
    ((ARIADNE, "(žiūri į dangų)"),),
    ((ARIADNE, "Siūlą pasilik. Man jo nebereikia."),),
)

# In the empty hall. The guest with the spear is not named.
MINOS_ANSWERS: Conversation = (
    (HERO, "Kodėl nepaaukojai to jaučio?"),
    (MINOS, "(ilgai tyli)"),
    (MINOS, "Atėjo vyras su ietimi. Paklausė: kam atiduoti tokį gražų?"),
)
MINOS_ALONE: tuple[Conversation, ...] = (
    ((MINOS, "Visi lauke. Čia pirmą kartą tylu."),),
    ((MINOS, "Eik. Tavęs ten laukia, ne manęs."),),
)

ICARUS_READY: tuple[Conversation, ...] = (
    ((ICARUS, "Tėvas jau surišo savo sparnus. Dabar žiūri į vėją."),),
    ((ICARUS, "Sako, skrisim per vidurį. Nei žemai, nei aukštai."),),
)

# At the bottom of the sea. After the first part she gives the ring.
AMPHITRITE_MEETS: Conversation = (
    (AMPHITRITE, "Turi jo akis. Kaip ir visi."),
    (HERO, "Tu pyksti?"),
    (AMPHITRITE, "Ant jo. Ne ant tavęs."),
)

AMPHITRITE_SENDS: Conversation = ((AMPHITRITE, "Eik. Jis bijo šito pokalbio labiau už tave."),)

AMPHITRITE_WAITS: tuple[Conversation, ...] = (
    ((AMPHITRITE, "Grąžink žiedą. Karaliai nemoka laukti."),),
    ((AMPHITRITE, "Jis vis dar stovi vartuose. Geras ženklas."),),
)

POSEIDON_MEETS: Conversation = (
    (HERO, "Kur buvai visus tuos metus?"),
    (POSEIDON, "Kiekvienoje bangoje, prie kurios užmigai."),
    (HERO, "Polifemas irgi miegojo prie jūros."),
    (POSEIDON, "Jis stiprus."),
    (HERO, "Jis buvo mažas."),
    (POSEIDON, "..."),
    (POSEIDON, "Taip."),
    (POSEIDON, "Imk bangą. Pašauksi, ir ji ateis. Bet ją išgirsiu ne tik aš."),
    (HERO, "O kas dar?"),
    (POSEIDON, "Tas, nuo kurio jus slėpiau."),
)

POSEIDON_WAITS: tuple[Conversation, ...] = (
    ((POSEIDON, "Eik pas brolį. Dabar jam reikia tavęs, ne manęs."),),
    ((POSEIDON, "Kai būsi prie jūros, aš girdėsiu."),),
)

SECOND_CHAPTER_ENDS = "Antro skyriaus pabaiga"
THIRD_CHAPTER_ENDS = "Trečio skyriaus pabaiga"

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

# He has closed the cave and counts his sheep. There are six of them, see PLACES in server/homecoming.py.
POLYPHEMUS_COUNTS: Conversation = (
    (VOICE, "Penkios, šešios... (pauosto) Septynios."),
    (HERO, "Aš ne avis."),
    (VOICE, "Matau. Avys nevaikšto su ginklu."),
    (HERO, "Tai tu išvarei vilkus."),
    (VOICE, "Jie ėdė mano avis. O tu ko atėjai?"),
    (HERO, "Pažiūrėti, kas vaikšto naktimis."),
    (POLYPHEMUS, "Polifemas. Pažiūrėjai."),
)

# He is beaten and sits on the ground.
LOWERS_WEAPON = "(nuleidžia ginklą) Vadinasi, ir mano."
POLYPHEMUS_TELLS: Conversation = (
    (POLYPHEMUS, "(pauosto) Jūra. Tu kvepi jūra."),
    (HERO, "Mane atnešė banga."),
    (POLYPHEMUS, "O mane banga paliko. Čia, ant akmenų."),
    (HERO, "Kas tavo tėvas?"),
    (POLYPHEMUS, "Tas pats, kuris siunčia bangas. Poseidonas."),
    (HERO, LOWERS_WEAPON),
    (POLYPHEMUS, "Jus jis paslėpė. O manęs – ne."),
    (HERO, "Gal manė, kad tau slėptis nereikia."),
    (POLYPHEMUS, "Buvau mažas. Kaip avis."),
    (POLYPHEMUS, "Buvo atėjęs vienas, su ietimi. Klausė, kur jūros vaikai."),
    (HERO, "Ką pasakei?"),
    (POLYPHEMUS, "Kad nežinau. Tada ir nežinojau."),
)

# He has opened the cave, and it is morning.
GIVES_FLEECE = "Jūra plati. Irklų neužteks. (numeta avies kailį) Burei."
POLYPHEMUS_LETS_GO: Conversation = (
    (POLYPHEMUS, "Kur dabar?"),
    (HERO, "Į Kretą. Ten mūsų brolis. Tesėjas."),
    (POLYPHEMUS, GIVES_FLEECE),
    (HERO, "O avis?"),
    (POLYPHEMUS, "Sena buvo. Geras kailis. Vėją laiko."),
    (HERO, "Ačiū, broli."),
    (POLYPHEMUS, "(patyli) Eik. Ir uždaryk vartelius. Avys išbėgios."),
)
