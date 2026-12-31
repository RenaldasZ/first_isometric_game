# 1 skyriaus planas: sala

Istorija aprašyta faile [istorija.md](istorija.md). Čia – kokia tvarka ją dedame į žaidimą.
Ką apie veikėjus ir laikus sako senovės šaltiniai, surašyta faile [zinios.md](zinios.md).
Po kiekvieno žingsnio žaidimas veikia, ir jį galima išbandyti.

## Jau yra

- [x] Sala, jūra, kolonos, alyvmedis
- [x] Kaimietis su šakėmis, ėjimas, keli žaidėjai
- [x] Ciklopas, kova, mirtis ir atgimimas

## Žingsniai

- [x] **1. Personažo susikūrimas.** Langas prieš žaidimą: vaikinas ar mergina, vardas, plaukai, spalvos,
      daiktas iš pintinės. Mergina tokia pat stipri kaip vaikinas, skiriasi tik išvaizda.
      Vardai matomi virš galvų, visi žaidėjai mato vienas kito išvaizdą.
      Prieš langą rodoma įžanga: audros naktį banga atneša pintinę, o Aitra su žibintu ją randa ir atidengia kūdikį.
      Naujokas ją mato iš karto prisijungęs, kiti – paspaudę „+ Naujas personažas“. Esc ją praleidžia.
- [x] **2. Išsaugojimas.** Serveris prisimena iki 3 personažų, paleidus žaidimą renkiesi iš sąrašo.
- [x] **2b. Paskyros.** Vardas ir slaptažodis: savo personažus rasi iš bet kurio kompiuterio.
      Slaptažodžio reikia tik pirmą kartą, paskui kompiuteris tave prisimena, kol atsijungi.
      Seni personažai pereina į pirmą paskyrą, sukurtą tame pačiame kompiuteryje.
      Slaptažodį galima pasikeisti personažų sąrašo lange. Pamirštą pakeičia serverio šeimininkas: `python -m server.set_password VARDAS`.
      Per internetą žaidimas jungiasi tik šifruotu ryšiu (wss), kad slaptažodžio niekas neperskaitytų pakeliui.
      Serveris tam jau paruoštas, sertifikatą gausime kartu su vieta internete.
- [x] **2c. Susirašinėjimas.** Enter atidaro eilutę, dar kartą Enter išsiunčia, Esc uždaro.
      Žinutę mato visi saloje: virš veikėjo galvos ir lango kampe. Po kelių sekundžių ji dingsta,
      o atidarius eilutę vėl matosi paskutinės. Serveris žinučių nesaugo.
      Iki 5 žinučių per 10 sekundžių, kad niekas neužverstų ekrano kitiems. Balsą kol kas atstoja „Discord“.
- [x] **3. Aitra ir pokalbiai.** Ji stovi prie alyvmedžio, su ja galima kalbėtis.
      Tokių pokalbių reikės visiems vėlesniems veikėjams.
- [x] **4. Kaimelis.** Aitros namelis, laužas, valtis, daržas: matosi, kad čia gyvenama.
      Į namelį įeiti dar negalima, o prie laužo ir valties kol kas nėra ką veikti.
- [x] **5. Užduotys.** Ryto darbas su šakėmis. Ekrane matosi, ką dabar daryti.
      Žaidėjas pabunda tuščiomis rankomis. Po daržovių (5b) Aitra liepia paimti šakes prie namelio ir sugrėbti šieną už laužo.
      Kol neturi šakių, pulti negali, bet ir ciklopas jo nepuola.
      Kiekvienas žaidėjas turi savo eigą, serveris ją prisimena.
      Kai kas nors grėbia, kiti mato judesį, bet ne kupetas: kiekvienas mato savo.
- [x] **5b. Daržovės.** Pirmas Aitros darbas visiems: prirauti pilną krepšį ropių, kopūstų ir svogūnų.
      Už tai ji duoda ryšulėlį su duona ir sūriu: atstato 60 gyvybių (klavišas F).
      Suvalgius reikia grįžti pas Aitrą, ir ji duoda naują. Vienu metu galima turėti tik vieną.
      Šieno grėbimas eina po to, nes su juo žaidėjas gauna ginklą – šakes.
- [x] **6. Ciklopo užpuolimas.** Baigus ryto darbus, jis išlipa iš jūros ir krisdamas pasako savo žodžius.
      Laimi kiekvienas, kuris jį bent kartą sužeidė, net jei paskutinį smūgį sudavė kitas.
      Kiekvienas naujokas mato, kaip jo ciklopas išlipa iš jūros. Jei saloje jau yra kitas ir su juo niekas nekovoja,
      jis grįžta į jūrą. Jei kiti kovoja, naujoko ciklopas palaukia, o naujokas gali padėti ir gauti patirties.
      Serveris kiekvieno pergalę prisimena atskirai.
      Jis puola tik tuos, dėl kurių atėjo, ir tuos, kurie jį užpuolė: kiti gali ramiai dirbti.
      Kartu su juo ateina audra. Išlipęs jis suriaumoja. Netekęs pusės gyvybių įniršta ir puola dažniau.
      Smūgį į žemę parodo raudonas ratas: iš jo reikia spėti išbėgti. Keliems žaidėjams jis stipresnis.
      Kol užpuolimas vyksta, tiems, dėl kurių jis atėjo, Aitra naujo ryšulėlio neduoda. Po kovos ji pasako dalį tiesos.
- [x] **7. Lygiai.** Iki 10 lygio. Patirties duoda daržovės, sugrėbtos kupetos ir nugalėtas ciklopas.
      Kiekvienas lygis prideda 12 gyvybių ir 2 žalos. Lygis matosi prie vardo, patirtis – juostelėje po gyvybėmis.
      Už ciklopą kiekvienas gauna visą patirtį (200), jei nuėmė bent dešimtadalį jo gyvybių, o kas mažiau – mažesnę dalį.
- [x] **7a. Kriauklė.** Po pergalės ciklopas pats nebegrįžta. Kas nori dar kartą su juo kovoti ir stiprėti,
      papučia į kriauklę ant kranto (klavišas E), ir jis vėl išlipa iš jūros. Keli gali jį kviesti kartu.
      Kol saloje yra ciklopas, net ir nugalėtas, jūra į kriauklę neatsako.
- [x] **7c. Garsai.** Bangos, žuvėdros, laužas, žingsniai, darbai, kova, kriauklė, audra ir ciklopo riaumojimas.
      Kuo toliau, tuo tyliau. Pakilus lygiui suskamba švelnus, lėtai išaugantis garsas, o visi kiti garsai trumpam pritilsta. Klavišas M garsus išjungia ir vėl įjungia. Muzikos dar nėra.
- [x] **7d. Sunkus akmuo.** Po pokalbio apie tėvą Aitra pasako, kur jis guli: salos vakaruose. Ant jo iškaltas trišakis.
      Žaidėjas bando pakelti (klavišas E), bet akmuo nė nekrusteli. Tada Aitra pataria sustiprėti.
- [x] **7b. Šernai.** Pietų pievose ganosi penki. Patys nepuola. Sužeistas šernas kasa koja žemę ir bėga tiesiai: žingtelėk į šoną, ir jis apsvaigs. Po 30 patirties už kiekvieną.
- [x] **8. Akmuo pakyla.** Nuo 4 lygio. Iš po jo kyla šviesa ir trišakis: stipresnis už šakes ir siekia toliau (beveik 3 langelius).
      Perskaitęs Tesėjo įrašą, žaidėjas dovaną parodo Aitrai. Akmuo nukrenta atgal, nes kiekvienas jį pakelia pats.
- [x] **8a. Kiti du ginklai.** Kirvis lėtas, bet stiprus. Kalavijai silpnesni, bet labai greiti, ir su jais reikia prieiti arti. Dovana priklauso nuo daikto iš pintinės: kriauklei – trišakis, inkarui – dviašmenis kirvis,
      plunksnai – du trumpi kalavijai.
- [x] **8b. Šernų vadas.** Didelis senas šernas su randais ir bronziniu antkakliu, su kuriuo išbandomas naujas ginklas.
      Ateina iš pietų, kai Aitra pamato dovaną. Pats nepuola. Kiti šernai laikosi nuo jo atokiau.
      Puola tris kartus iš eilės ir tik tada apsvaigsta. Netekęs pusės gyvybių pasišaukia du šernus; jam kritus jie pabėga.
      Kai prie kovos prisideda dar vienas žaidėjas, vadas iškart sustiprėja. Patirtis (250) dalijama kaip už ciklopą.
      Kai jis krinta, žaidėjas ant jo kaklo randa bronzinį antkaklį su iškalta ietimi: kamera trumpam priartėja.
      Aitra ženklą atpažįsta, bet vardo nesako, ir liepia šiąnakt nemiegoti prie jūros. Tai veda į 9 žingsnį.
- [x] **9. Naktis ir banga.** Skyriaus pabaiga.
      - [x] **Vakaras ir naktis.** Po pokalbio apie antkaklį per 45 sekundes nusileidžia saulė ir pateka mėnulis.
            Šviečia laužas ir namelio langas, skraido jonvabaliai, girdėti tikri lauko svirpliai ir apuokėlis.
            Naktį mato tik tas žaidėjas, kuris iki jos priėjo: kitiems tuo metu tebėra diena.
      - [x] **Banga.** Kai kurį laiką tamsu ir ramu, viskas nutyla, jūra atsitraukia, o tada banga užlieja krantą
            beveik iki laužo. Balsas iš bangų: „Dar vienas.“
            Jei tuo metu žaidėją kas nors užpuola, vanduo atslūgsta, o vėliau viskas prasideda iš naujo.
      - [x] **Skyriaus pabaiga.** Antra, didesnė banga užgesina laužą, parverčia žaidėją ir nuneša. Ekranas užtemsta,
            pasirodo pabaigos žodžiai. Rytą žaidėjas pabunda ant miško kranto, atsikelia ir pasiima ginklą. Serveris įsimena, kad skyrius baigtas, todėl banga nebesikartoja.

## 2 skyrius. Miškas

- [x] **1. Miško vieta.** Atskiras žemėlapis: krantas, takas, upelis su tiltu, laukymė ir išvirtęs medis.
      Medžiai prasiskleidžia ten, kur stovi žaidėjas, kad jis visada matytųsi. Miške visada rytas.
      Serveris laiko dvi vietas vienu metu: matai tik tuos, kas yra ten pat, bet žinutės pasiekia visus.
      Baigę salą, valtimi (klavišas E arba pelė) plaukia į mišką ir atgal.
- [x] **1a. Miško garsai.** Tikri miško paukščiai ir upelis. Kuo arčiau vandens, tuo upelis garsesnis, o jūra girdėti tik prie kranto.
- [x] **2. Heraklis.** Didelis vyras su liūto kailiu ir vėzdu stovi laukymėje. Pirmame pokalbyje paaiškėja, kas jis
      ir kad čia pat mokė Tesėją. Vardas virš galvos atsiranda tik tada, kai žaidėjas jį sužino.
- [x] **3. Tikri smūgiai** (klavišai **Q** ir **R**; W netiko, nes juo einama). Kiekvienas ginklas turi po du:
      trišakis – „Gilus dūris“ ir „Šienapjūtė“, kirvis – „Platus kirtis“ ir „Žemės skėlimas“,
      kalavijai – „Žirklės“ ir „Viesulas“. Jie kerta visus priešus savo plote, o po to reikia palaukti kelias sekundes.
      Heraklis jų išmoko antrame pokalbyje: po tris kartus į šiaudinį stulpą. Skaičiai derinami faile `shared/skills.py`.
- [x] **4. Miško priešai: Likaono vilkai.** Heraklis parodo kelią, vilkai apsupa ir puola paeiliui, paskutinis išeina pats Likaonas.
      Po kovos žaidėjas grįžta pas Heraklį, ir paaiškėja, kad vilkai bėgo nuo kažko didelio.
- [x] **5. Ikaras.** Tekstas parašytas (`docs/istorija.md`), išvaizda ir susitikimas miške padaryti:
      Ikaras iškrenta iš medžio, sėdi po juo ir pasakoja apie tėvą. Penkios plunksnos prie upelio ir vaškas
      iš drevės su bitėmis irgi jau yra. Vaškui sulipus jis skrenda, krinta į krūmą
      ir papasakoja apie olą tako gale.
- [x] **6. Polifemas.** Tekstas parašytas (`docs/istorija.md`), išvaizda padaryta.
      Pieva po uola, ola ir užduotis „Apžiūrėk olą tako gale“ jau yra.
      Pievoje ganosi ir bliauna šešios avys. Įėjus į olą sutemsta, įkrenta malkos, pareina avys ir Polifemas,
      jis akmeniu užrita angą ir prakalbina žaidėją. Visos trys kovos dalys jau yra: jis daužo kuoka,
      netekęs trečdalio gyvybių mėto uolas, nuo kurių subyra stulpai, o likus trečdaliui trenkia į laužą ir dūmuose tik klausosi.
      Dalių ribos: `THROWS_BELOW` ir `BLIND_BELOW` faile `shared/polyphemus.py`. Nugalėtas jis atsisėda ir papasakoja,
      kas jo tėvas, o tada nurita akmenį: lauke rytas. Kas tai išgirdo, tam `knows_father` (`shared/quests.py`).
- [x] **7. Į Kretą.** Polifemas numeta avies kailį, žaidėjas jį užsikiša už diržo ir nuneša prie valties, kur laukia Ikaras.
      Jiedu išplaukia su avikailio bure: „Antro skyriaus pabaiga“. Plaukimą ir kailį mato tik pats žaidėjas.
      Tamsoje paruošiama Kreta, ir valtis priplaukia jau ten.
- [x] **8. Kad nestrigtų.** Vieta kuriama dalimis tamsoje, paparčiai sujungti, kas toli už ekrano – nepiešiama,
      o kraštai glotninami 4 taškais, o ne 16 (`client/ui/picture.py`).

## 3 skyrius. Labirintas

- [x] **1. Išvaizda.** Visi trečio skyriaus veikėjai jau žaidime.
- [x] **2. Krantas ir sosto salė.** Vakaras, kalva su rūmais, prie valties laukia Ikaras. Pro duris įeinama į Mino salę.
      Žemėlapiai: `shared/crete.py` ir `shared/throne_hall.py`. Kalva tikra: žemės aukštį duoda `hill_height`.
      Valtis plaukia ratu: miškas, Kreta, sala, miškas.
- [x] **3. Minas ir žiedas.** Pokalbis salėje ir žiedas, įmestas į jūrą. Metimą mato tik tas žaidėjas, kuris kalbasi.
- [x] **4. Jūros dugnas.**
      - [x] **Nėrimas, dugnas ir rūmai.** Po Mino pokalbio šalia valties galima nerti į jūrą (E arba pelė).
            Žemėlapis: `shared/seabed.py`, vaizdas: `client/world/seabed.py` ir `sea_palace.py`, nėrimas: `client/scenes/dive.py`.
            Išnirti galima visada. Brendimą ir grimzdimą mato tik pats žaidėjas.
      - [x] **Delfinai.** Trys, sukurti mūsų pačių (`client/world/dolphins.py`). Plaukia prieš žaidėją iki Amfitritės. Balsų dar neturi.
      - [x] **Amfitritė ir Poseidonas.** Ji paduoda žiedą, tada jis išeina iš tamsos. Kiekvienas žaidėjas mato savo.
- [x] **5. Žiedas grąžintas.** Minas jį pasuka rankoje, užsimauna ir leidžia į labirintą. Žiedo kelias: `ring` faile `shared/quests.py`.
- [x] **6. Galia „Banga“.** Po pokalbio su Poseidonu veikia mygtukas T: aplink žaidėją pakyla vanduo ir nubloškia priešus. Šernai ir vilkai nulekia toliausiai, vadai ir ciklopas – arčiau, o Polifemo ji nepajudina
- [ ] **7. Jaučių kiemas.**
      - [x] **Kiemas ir pirmas pokalbis.** Į jį veda antros sosto salės durys, kai Minas atgauna žiedą. Vieta gali turėti kelias duris:
            `doors` faile `shared/places.py`. Žemėlapis: `shared/bull_yard.py`, vaizdas: `client/world/bull_yard.py` ir `bull_painting.py`.
            Ką Ariadnė jau pasakė, saugo `leap` faile `shared/quests.py`.
      - [x] **Šuolis.** Jautis bėga auksine juosta, o žaidėjas reikiamu metu spaudžia tarpą. Reikia trijų gerų šuolių.
            Kada šokti ir kaip jautis bėga: `shared/bull_leap.py`, ką jis daro: `server/bull.py`, užuominos: `client/scenes/bull_lesson.py`.
      - [ ] **Jaučio balsas.** Reikia tikro įrašo. Dabar girdėti tik jo žingsniai ir smėlis.
      - [x] **Siūlų kamuolys.** Po trijų šuolių Ariadnė jį numeta žaidėjui, ir jie pasikalba apie jos brolį.
            Padavimas: `client/scenes/thread_gift.py`. Ar žaidėjas jį turi, saugo `has_thread` faile `shared/quests.py`.
- [x] **8. Dedalas.** Labirinto durys su grotomis yra tolimojoje kiemo sienoje, dešinėje. Už jų Dedalas kala akmenį, ir tai girdi visas kiemas.
      Su juo galima kalbėtis, kai žaidėjas turi siūlą. Durys: `client/world/labyrinth_door.py`, Dedalas: `client/scenes/daedalus.py`.
      Ar jau kalbėta, saugo `has_met_daedalus` faile `shared/quests.py`.
- [x] **9. Labirintas.** Po pokalbio su Dedalu kairė grotų pusė atidaryta.
      - [x] Žemėlapis, tamsa, fakelas ir siūlas. Žemėlapis nupieštas ženklais faile `shared/labyrinth.py`: jį galima keisti kaip tekstą.
            Fakelo šviesa neina kiaurai sienų (`client/world/wall_map.py`), o sienos prieš žaidėją nusileidžia, kad jo neuždengtų.
            Siūlas pririštas prie durų (`client/scenes/thread_way.py`). Išėjus arba prisijungus iš naujo jis rišamas iš naujo.
            Ginklai lieka kieme, ir kovai su Minotauru jų nereikia.
      - [x] Tesėjas tolimiausiame kambaryje (`DEEP_ROOM`) ir pokalbis su juo: `client/scenes/theseus.py`.
            Jis sėdi, nes sužeista koja. Vardas virš galvos atsiranda po pokalbio. Ar jau kalbėta, saugo `has_met_theseus`.
      - [x] Atėniečiai už Tesėjo: septyni vaikinai ir septynios merginos (`client/scenes/athenians.py`, `client/world/crowd.py`).
- [x] **10. Minotauras.** Laukia didžiojoje salėje (`DARK_HALL`), jo žingsniai girdėti iš toli.
      Taisyklės: `shared/minotaur.py`, ką jis daro: `server/minotaur.py`, ką mato žaidėjas: `client/scenes/asterius.py`.
      Jį silpnina tik siena: žaidėjas turi peršokti arba pasitraukti. Jei jis ką nors parbloškia, siena jo nebesusilpnina.
      Žuvęs žaidėjas atsigauna prie Tesėjo. Kai salė ištuštėja, po 45 sekundžių kova prasideda iš naujo.
      Kai jis pašaukiamas vardu ir pamato žvaigždes, laimi visi, kas kovojo arba yra salėje.
      - [ ] **Minotauro balsas.** Reikia tikro jaučio įrašo.
- [x] **11. Miestas.** Minia, Tesėjas, Ariadnė ir Minas. Kiek žaidėjas jau nuėjo, saugo `asterius` faile `shared/quests.py`.
      - [ ] **Minios šauksmai.** Dabar matyti tik žodžiai virš galvų. Reikia tikro įrašo.
- [x] **12. Išplaukimas.** Dedalas ir Ikaras praskrenda (`client/scenes/fly_over.py`), Tesėjo laivas (`client/world/ship.py`),
      sūkurys ir „Trečio skyriaus pabaiga“ (`client/scenes/homeward.py`). Po jos žaidėjas pabunda saloje.
      Dedalo sparnai yra jo modelyje, bet iki tos akimirkos paslėpti (`ALL_PARTS` faile `client/world/looks.py`).

## Vėliau

- **Instrukcijos žaidėjui.** Kada šokti per jautį, parodo ratas aplink žaidėją (`client/world/leap_sign.py`): kai jis pažaliuoja, reikia spausti tarpą.
  Jei kur nors kitur neaišku, ką daryti, pataisyti ir ten.

- **Grafika.** Padaryta po 3 skyriaus. Ką keisti toliau, pirma išbandyti kopijoje: paveikslėliai prieš ir po, ir kiek laiko trunka kadras.
  0. Medžiai, krūmai ir gėlės iš šakelių, nufotografuotų „Blender 5.3“ (`tools/plant_pictures.py`), graikiški ąsočiai
     (`tools/make_jars.py`), drugeliai ir nauji ekrano skydeliai (`client/ui/frames.py`).
  1. Švelnūs šešėliai kampuose ir po daiktais (angl. *ambient occlusion*) ir švytėjimas aplink ugnį: `client/ui/picture.py`.
  2. Odos atspalviai, audinio siūlai, plaukų ir bronzos blizgesys, dangus ir saulės blyksniai vandenyje: `client/world/shaders.py`.
  3. Dar nepadaryta: šlapio akmens blizgesys.

## Ką dar reikia sutarti

- **Šernai.** Juos siunčia Arėjas, bet žaidėjas tai sužino tik vėliau. Aitra sako tik tiek: „Kažkas atsiuntė.“
