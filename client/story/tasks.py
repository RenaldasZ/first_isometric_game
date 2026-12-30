"""What the player has to do now, in the words of the game."""
from shared.quests import DRILLS, LEAPS, LIFT_LEVEL, WOLVES, Quest
from shared.world import HAY_TILES, VEGETABLES


def task_title(quest: Quest, is_hunted: bool) -> str:
    match quest.stage:
        case "done":
            return "Užpuolimas" if is_hunted else "Po darbų"
        case "won":
            return "Po kovos"
        case "told" | "tried":
            return "Sunkus akmuo"
        case "growing":
            return "Stiprėk"
        case "lifted":
            return "Dovana"
        case "gifted" | "proved":
            return "Šernų vadas"
        case "warned":
            return "Vakaras"
        case "returned" if quest.asterius == "sailed":
            return "Po Kretos"
        case "returned" if quest.has_departed:
            return "3 skyrius. Kreta" if quest.place in ("crete", "throne", "yard", "labyrinth", "seabed") else "Į Kretą"
        case "returned" if quest.has_met_heracles and quest.lesson != "learned":
            return "Heraklio pamoka"
        case "returned" if quest.wolf_hunt != "none" and quest.lycaon != "told":
            return "Likaono gauja"
        case "returned" if quest.seeks_cave or quest.left_cave_early:
            return "Ola"
        case "returned" if quest.has_fleece:
            return "Į Kretą"
        case "returned":
            return "2 skyrius. Miškas"
        case _:
            return "Ryto darbas"


def task_text(quest: Quest, level: int, is_attacked: bool, is_hunted: bool, has_seen_depth: bool = False) -> str:
    """One line for the corner of the screen; empty when there is nothing to do.

    is_attacked: a living cyclops is here. is_hunted: he came for this player.
    has_seen_depth: the player has found the farthest room of the labyrinth.
    """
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
        case "done" if is_hunted:
            return "Nugalėk ciklopą"
        case "done":  # the cyclops must be a surprise, so nothing here tells that he will come
            return "Darbai baigti. Pailsėk"
        case "won":
            return "Pasikalbėk su Aitra"
        case _ if quest.can_call_cyclops and is_hunted:
            return "Nugalėk dar vieną ciklopą"
        case _ if quest.can_call_cyclops and is_attacked:
            return "Padėk kitiems nugalėti ciklopą"
        case "told":
            return "Pakelk akmenį salos vakaruose"
        case "tried":
            return "Grįžk pas Aitrą"
        case "growing" if level >= LIFT_LEVEL:
            return "Jėgų užteks. Pakelk akmenį!"
        case "lifted":
            return "Parodyk Aitrai, ką radai"
        case "gifted":
            return "Nugalėk seną šerną pietuose"
        case "proved":
            return "Papasakok Aitrai apie antkaklį"
        case "warned":
            return "Temsta. Būk arčiau laužo"
        case "returned" if quest.has_met_theseus and quest.place in ("crete", "throne", "yard", "labyrinth", "seabed"):
            return _after_theseus(quest)
        case "returned" if quest.asterius == "sailed":
            return "Tęsinys dar kuriamas"
        case "returned" if quest.place == "seabed":
            match quest.ring:
                case "none":
                    return "Sek paskui delfinus"
                case "given":
                    return "Pasikalbėk su Poseidonu"
                case "heard":
                    return "Išnirk ir grąžink žiedą Minui"
            return "Išnirk ir grįžk į rūmus"
        case "returned" if quest.place == "labyrinth":
            return "Pasikalbėk su vyru prie sienos" if has_seen_depth else "Ieškok kelio gilyn"
        case "returned" if quest.place == "yard" and quest.has_met_daedalus:
            return "Eik į labirintą"
        case "returned" if quest.place == "yard" and quest.has_thread:
            return "Eik prie labirinto durų"
        case "returned" if quest.place == "yard" and quest.learns_leap:
            return f"Peršok per bėgantį jautį: {quest.leaps} / {LEAPS}"
        case "returned" if quest.place == "yard" and quest.awaits_thread:
            return "Pasikalbėk su Ariadne"
        case "returned" if quest.place == "yard":
            return "Pasikalbėk su mergina prie smėlio"
        case "returned" if quest.place == "throne" and quest.can_enter_yard:
            return "Eik į vidinį rūmų kiemą"
        case "returned" if quest.place == "crete" and quest.can_enter_yard:
            return "Grįžk į rūmus"
        case "returned" if quest.place in ("crete", "throne") and quest.brings_ring:
            return "Grąžink žiedą Minui"
        case "returned" if quest.place == "throne" and quest.has_met_minos:
            return "Išeik iš rūmų ir eik prie jūros"
        case "returned" if quest.place == "crete" and quest.has_met_minos and quest.crete != "landed":
            return "Nerk į jūrą šalia valties"
        case "returned" if quest.place == "throne":
            return "Pasikalbėk su karaliumi"
        case "returned" if quest.place == "crete":
            return "Pasikalbėk su Ikaru" if quest.crete == "landed" else "Apžiūrėk rūmus ant kalvos"
        case "returned" if quest.has_departed and quest.place == "forest":
            return "Plauk valtimi į Kretą"
        case "returned" if quest.place == "cave":
            return ""
        case "returned" if quest.place != "forest":
            return "Plauk valtimi į mišką"
        case "returned" if quest.seeks_companion:
            return "Nunešk kailį prie valties"
        case "returned" if quest.can_depart:
            return "Lipk į valtį"
        case "returned" if quest.seeks_cave:
            return "Apžiūrėk olą tako gale"
        case "returned" if quest.left_cave_early:
            return "Grįžk į olą tako gale"
        case "returned" if quest.gathers_feathers:
            return f"Surink gervių plunksnas prie upelio: {sum(quest.feathers)} / {len(quest.feathers)}"
        case "returned" if quest.seeks_wax:
            return "Paimk vaško iš drevės prie vilkų tako"
        case "returned" if quest.awaits_wings:
            return "Palauk, kol sulips Ikaro sparnai"
        case "returned" if quest.icarus == "flown":
            return "Pasitik Ikarą"
        case "returned" if quest.has_all_feathers or quest.brings_wax or quest.icarus == "ready":
            return "Grįžk pas Ikarą"
        case "returned" if quest.seeks_icarus:
            return "Apžiūrėk taką už nuvirtusio medžio"
        case "returned" if quest.lycaon == "beaten":
            return "Grįžk pas Heraklį"
        case "returned" if quest.lycaon == "met":
            return "Nugalėk Likaoną"
        case "returned" if quest.wolf_hunt == "told":  # Lycaon must be a surprise
            return "Apžiūrėk vilkų guolį miško gilumoje"
        case "returned" if quest.wolf_hunt == "hunting":
            return f"Nugalėk vilkus: {quest.wolves_beaten} / {WOLVES}"
        case "returned" if quest.wolf_hunt == "beaten":
            return "Grįžk pas Heraklį"
        case "returned" if quest.lesson == "learned":
            return "Pasikalbėk su Herakliu"
        case "returned" if quest.lesson == "practice" and not quest.is_drilled:
            first, second = quest.drills
            return f"Smok į stulpą.  Q: {first} / {DRILLS}   R: {second} / {DRILLS}"
        case "returned" if quest.lesson == "practice":
            return "Grįžk pas Heraklį"
        case "returned" if quest.has_met_heracles:
            return "Paprašyk Heraklio pamokos"
        case "returned":
            return "Eik taku ir apsižvalgyk"
        case "growing":
            return "Medžiok šernus arba papūsk į kriauklę"
        case _:
            return ""


def _after_theseus(quest: Quest) -> str:
    """The end of the third chapter."""
    match quest.asterius:
        case "none":
            return "Eik ten, iš kur girdisi žingsniai" if quest.place == "labyrinth" else "Grįžk į labirintą"
        case "calmed":
            return "Grįžk pas Tesėją" if quest.place == "labyrinth" else "Grįžk į labirintą"
        case "sailed":
            return "Tęsinys dar kuriamas"
        case "told" if quest.place == "throne":
            return "Pasikalbėk su Minu"
        case "told" if quest.place == "crete":
            return "Užeik į rūmus"
        case "led" | "cheered" | "asked" | "parted" if quest.place != "crete":
            return "Išeik iš rūmų" if quest.place == "throne" else "Grįžk prie rūmų"
        case "led":
            return "Pasikalbėk su Tesėju"
        case "cheered":
            return "Pasikalbėk su Ariadne"
        case "asked":
            return "Eik prie jūros, kur laukia Tesėjas"
        case "parted":
            return "Lipk į savo valtį"
    return "Grįžk į rūmus"
