# eNEWS robotas

Iš Excel sąrašo pats atlieka eNEWS (Nissan B2B) darbą kiekvienai naujai mašinai:

1. įveda VIN ir uždaro „Atidavimas klientui“ langelį (X);
2. **Akumuliatorius** → *Perdavimas klientui* → *Midtronics* → 3 kodo dalys → **Validate**;
   jei ne „Good battery“ (blogas akumuliatorius, panaudotas kodas ar kita klaida),
   eilutė nuspalvinama **oranžine**, o robotas eina prie kitos mašinos;
3. **Automobilis** → **PDI** → data → varnelė prie „VEIKSMAS“ → **Išsaugoti ir uždaryti**;
4. **Update** → Warranty Start Date, valstybinis numeris, rida 5 → **Confirm** → **Save**;
5. **WBMR** → **Drukāt** (sertifikatas: ant paprasto ir ant lipnaus popieriaus) →
   **Techninės priežiūros planas** → **Drukāt** (tik ant lipnaus);
6. eilutė nuspalvinama **žaliai**, o stulpelyje N įrašoma „Atlikta“ ir laikas.

Jau nuspalvintų eilučių (žalių, oranžinių) robotas neliečia.


## Registratorius – viena programa

**`Registratorius.bat`** (ir nuoroda „Registratorius“ darbalaukyje, sukuriama pirmą kartą)
atidaro vieną langą: **Šiandien**, **Mašinos**, **PDI lapai**, **CoC sandėlis**, **Nustatymai**.

* **Mašinos** – eNEWS robotas tiesiai lange: mašinų lentelė iš Excel (filtrai, pažymėjimas),
  Patikrinti / Pradėti / Stabdyti, režimai Žingsniais / Tik pažymėtos / Peržiūra / Bandymas,
  „Robotas laukia jūsų – Tęsti“ juosta, gyva eiga dešinėje, ataskaita pabaigoje. Paspaudus
  eilutę – taisymas (įrašoma į Excel), „Tęsti nuo sustojimo“, „Daryti iš naujo“, „Atspausdinti dar kartą“.
  Bandymo režime naudojama Excel kopija – tikras failas nepaliečiamas.
* **PDI lapai** – VIN įklijavimas arba iš Excel, skaičiai (pasikartoja, jau atsisiųsta, bus daroma),
  šiandien atsisiųstų sąrašas.
* **CoC sandėlis** – ta pati programa kaip svetainėje, iš šio kompiuterio (atsiunčiama į `coc_web`).
  Duomenis iš senos svetainės perkelkite vieną kartą: Atsarginė kopija → Atsisiųsti / Įkelti.
* **VIN paieška** (meniu viršuje arba Ctrl+K) – įvedus VIN pabaigą ar numerį rodoma mašinos kortelė:
  kur guli CoC (aplankas, kodas) arba kam atiduotas, garantijos būsena roboto Excel'yje ir partijose,
  atlikti žingsniai, PDI lapai ir sertifikatai (atidaromi paspaudus).
* **Atsarginė kopija kasdien** – roboto Excel, nustatymai, profilis ir visas CoC sandėlis su PDF į
  `OneDrive\Registratorius kopijos` (arba Dokumentai). CoC dalis – tuo pačiu formatu kaip sandėlio
  duomenų aplankas, todėl atkuriama per CoC → „Atkurti iš aplanko“ → kopijų aplanke `coc`.
* Po atnaujinimo Registratorius pats persikrauna į naują versiją.
* **Nustatymai** – Excel ir stulpeliai, eNEWS, spausdinimas (planas, spausdintuvai, lipnaus nuostatos,
  bandomasis lapas), eNEWS užrašai, duomenys, atnaujinimas.
* Veikia tik šiame kompiuteryje: vietinis serveris `http://127.0.0.1:8765`, langas – Chrome / Edge
  programos režimu su atskiru profiliu. Senas Tkinter langas (`paleisti.bat`) vis dar veikia.

## Excel

Robotas naudoja jūsų dabartinį failą tokį, koks jis yra:

| Stulpelis | Kas | Pvz. |
|---|---|---|
| B | VIN | TESTA000000000002 |
| E, G, I | Midtronics kodo trys dalys | TST02, 1T2T02, T0002 |
| K | PDI data (mėnuo.diena) | 09.22 |
| L | Tech. pradžia / Warranty Start Date | 09.24 |
| M | Valstybinis numeris | AAA002 |
| N | **robotas įrašo būseną** | Atlikta 2026-10-01 15:47 |

Metai imami einamieji. Jei stulpeliai kada nors pasikeis, juos galite pakeisti
`nustatymai.py` faile.

## Pirmas paleidimas (vieną kartą)

0. **Parsisiųskite robotą į darbo kompiuterį:** GitHub'e (prisijungę) atidarykite
   `rjotko-dotcom/coc-to-aiksteles`, pasirinkite šaką `ccr-44a38a81-hew5zi`,
   **Code → Download ZIP**, išarchyvuokite (pvz. į `Dokumentai\eNEWS`). Reikia tik
   aplanko `enews_robotas`.

1. Python jau turėtų būti įdiegtas (jo reikia ir CoC programai). Jei ne:
   https://www.python.org/downloads/, diegiant pažymėkite **„Add python.exe to PATH“**
   (administratoriaus teisių nereikia). Jei Python nėra, `paleisti.bat` tai ir parašys.
   Pirmas paleidimas iš interneto parsisiunčia bibliotekas (~1 min.).
2. **Spausdinimas** veikia be papildomų programų: robotas pats siunčia PDF į
   spausdintuvą. Skirtuke **Nustatymai → Spausdinimas** pasirinkite spausdintuvą
   (pvz. SHARP MX-3051 PCL6) ir lipnaus popieriaus tipą (**Labels**). Lipniam
   spausdinama vienpusiai, paprastam – spalvotai; numatytasis planas – tik lipnūs
   `1:lipnus, 2:lipnus` (1 – garantijos sertifikatas, 2 – TP planas); su paprastu –
   `1:paprastas, 1:lipnus, 2:lipnus`. Pakeitus spausdintuvo nuostatas per klaidą –
   **↶ Grąžinti ankstesnes** arba **Iš naujo (nuo numatytųjų)…**.
   Jūsų įprastos spausdintuvo nuostatos nekeičiamos. Mygtukai **Bandomasis lapas**
   leidžia patikrinti be eNEWS.
3. Paleiskite `paleisti.bat`, viršuje **Pasirinkti…** savo Excel failą, skirtuke
   **Nustatymai** pasirinkite spausdintuvus ir spauskite **Patikrinti**.

## Dokumentai → Excel (be perrašinėjimo)

Skirtukas **Dokumentai → Excel**: sumeskite iš el. laiško išsaugotus PDF – QA lapus (PDI +
akumuliatoriaus testo juostelė) ir technikos pasų PDF (gali būti daug puslapių viename faile).
Tvarka nesvarbi – kiekvienas puslapis atpažįstamas pats.

1. **① Skaityti dokumentus** – tekstas atpažįstamas šiame kompiuteryje (RapidOCR, be interneto,
   be DI paslaugų, be žetonų): VIN, testo kodas, testo data ir rezultatas, numeris (A),
   tech. pradžia (B). ~2–3 s vienam puslapiui.
2. Ranka rašyta PDI data atpažįstama ne visada – dukart spustelėkite eilutę, pažiūrėkite iškarpą ir
   įrašykite (pvz. `261103`). Raudonos eilutės – trūksta duomenų, geltonos – verta patikrinti
   (pvz. failo pavadinimas nesutampa su VIN lape).
3. **② Sukurti Excel ir naudoti robotui** – nauja partijos Excel `Darbalaukis\eNEWS partijos\`.
   Robotui reikalingi stulpeliai – tose pačiose vietose, o dešiniau – pastabos ir **iškarpos iš
   dokumentų** (PDI data, testo juostelė, tech. paso A/B/E), kad akimis palygintumėte.
   Geltoni langeliai – trūksta arba spėta. Lape „Pasai be QA“ – mašinos, kurių QA lapo negauta.

## Tik PDI lapai

Skirtukas **„PDI lapai“** – kai reikia tik PDI lapų (be akumuliatoriaus, garantijos ir kt.):

1. VIN **įklijuokite** į langelį (bet kaip: po vieną eilutėje, per kablelį, su kitu tekstu –
   robotas pats atrenka VIN ir pasikartojančius išmeta) arba spauskite **„Iš Excel failo…“**
   (bet koks Excel, VIN bet kuriame stulpelyje ar lape) ar **„Iš pažymėtų eilučių“**.
2. **▶ Atsisiųsti PDI lapus** → prisijunkite prie B2B, atsidarykite ENEWS, **Tęsti**.
3. Kiekvienam VIN robotas: VIN → rodyklė → X → **Automobilis** → **PDI** → varnelė prie
   **VEIKIMAS** → **Išsaugoti ir spausdinti**, ir PDF išsaugo:
   `Darbalaukis\PDI lapai\2026-10-26\PDI_<VIN>.pdf` (aplankas pagal tos dienos datą).
4. Pabaigoje – ataskaita ir atsidaro aplankas.

Kitą aplanką galima nurodyti Nustatymuose (`PDI_APLANKAS`). Su „BANDYMAS“ veikia netikrame eNEWS.

## Naršyklė: Chrome, Brave ar Edge

Nustatymai → **Naršyklė**: `auto` (Chrome, jei nėra – Brave, tada Edge), `chrome`, `brave`
arba `edge`. Kiekviena naršyklė turi savo roboto profilį, todėl pakeitus naršyklę prie
B2B reikės prisijungti vieną kartą iš naujo. **Brave:** jei B2B ar eNEWS kas nors
neveikia (neatsidaro langai, mygtukai), roboto Brave lange paspauskite liūto ženkliuką
adreso juostoje ir išjunkite **Shields** svetainei `eu.nissan.biz` – Brave tai įsimins.

## Išbandyti namuose, be B2B

Valdymo lange pažymėkite **„BANDYMAS be B2B (namuose)“** ir spauskite **▶ Pradėti**.

* Atsidaro **netikras eNEWS** – padarytas pagal tikro eNEWS nuotraukas, veikia tik
  Jūsų kompiuteryje (viršuje raudona juosta „BANDOMASIS eNEWS“). Tie patys skirtukai,
  „Atidavimas klientui“ langelis su X, Akumuliatorius → Perdavimas klientui →
  Midtronics → 3 kodo laukeliai, PDI langas, Update / Confirm / Save, WBMR ir Drukāt.
* Robotas dirba su **Excel kopija** (`bandymas/bandymui.xlsx`), tikras failas
  nepaliečiamas. Jei tikro Excel namuose nėra – sukuriamas pavyzdys su keliomis
  mašinomis (viena jau padaryta, viena su blogu akumuliatoriumi, viena su trūkstamu kodu).
* **Niekas nespausdinama** – žurnale parašoma, kas ir į kurį spausdintuvą būtų
  spausdinta, PDF išsaugomi aplanke `spausdinti`.
* Klaidoms išbandyti: kodas, prasidedantis **BAD** (pvz. `BAD01-1T2T02-T0002`) –
  „Replace battery“ (oranžinė eilutė); tas pats kodas antrai mašinai – „already used“.
* **„Nauja kopija“** – iš naujo nukopijuoja Excel ir galima bandyti dar kartą.

Taip galima pasitikrinti langą, Excel skaitymą, patikras, spalvinimą ir visą eigą.
Ko bandymas **negali** patikrinti – ar tikrame eNEWS mygtukai vadinasi lygiai taip
pat; tam darbe pirmą kartą naudokite „Žingsniais“ (žr. žemiau).

Netikrą eNEWS galima atsidaryti ir vieną, be roboto: `python netikras_enews.py`.

## Valdymo langas

Dukart spustelėjus **`paleisti.bat`** atsidaro valdymo langas (juodo lango nėra).

**Mašinos** – lentelė iš Excel:

* **balta** – paruošta, robotas darys;
* **geltona (!)** – darys, bet verta pažiūrėti (pvz. numeris ne ABC123 / EA1234 formos,
  data senesnė nei 90 d.);
* **raudona (✖)** – robotas jos **nedarys**, kol nepataisysite: trūksta kodo dalies,
  neaiški data, VIN su klaida, tas pats Midtronics kodas / VIN / numeris dviejose
  eilutėse (ir su jau padaryta);
* žalia / oranžinė – jau padaryta / blogas akumuliatorius (rodoma pažymėjus
  „Rodyti ir jau padarytas“).

**Dukart spustelėjus eilutę** galima pataisyti kodą, datas, numerį ar VIN. Lange
iškart matosi, kas bus įvesta į eNEWS (pvz. „PDI 22/09/2026“), o pataisymas
įrašomas į Excel. Dešinys pelės mygtukas → **„Daryti iš naujo“** nuima spalvą
(pvz. pakeitus akumuliatorių ir įrašius naują kodą).

Mygtukai:

| Mygtukas | Ką daro |
|---|---|
| ✔ Tikrinti | patikrina duomenis **ir kompiuterį**: ar Excel uždarytas, ar yra Chrome, ar spausdintuvai ir popieriaus tipas Labels su tokiais pavadinimais tikrai yra |
| ▶ Pradėti | paleidžia robotą (pirma dar kartą patikrina) |
| Tęsti ⏎ | kai robotas laukia jūsų (prisijungimas, „Žingsniais“ režimas, lipnus popierius) |
| ■ Stabdyti | sustabdo; nebaigta mašina lieka nenuspalvinta ir bus daroma kitą kartą |
| Diagnostika | išsaugo eNEWS puslapius, jei robotas kur nors neranda mygtuko |

Apačioje **„Ką daro robotas“** – kiekvienas veiksmas realiu laiku, o lentelėje
mėlynai pažymėta mašina, kurią daro dabar.

**Nustatymai** – Excel stulpeliai, rida, datos formatas, spausdintuvai, popieriaus tipas, ką kaip spausdinti
(išsirenkami iš sąrašo). **eNEWS užrašai** – mygtukų ir laukelių pavadinimai, pagal
kuriuos robotas juos randa; jei Nissan ką nors pervadins, pakeisite čia, kodo liesti
nereikia. Viskas išsaugoma `nustatymai.json`.

## Kasdien

1. Excel'yje suveskite mašinas, **išsaugokite ir uždarykite**.
2. `paleisti.bat` → **Perskaityti** → pataisykite raudonas eilutes → **▶ Pradėti**.
3. Atsidariusiame Chrome prisijunkite prie Nissan B2B (pirmą kartą; vėliau
   prisijungimą atsimins), atsidarykite **ENEWS** ir lange spauskite **Tęsti**.
4. Toliau robotas dirba pats. Klaidų nuotraukos – aplanke `klaidos`.

### Saugiai tikrame B2B: PERŽIŪRA

Pažymėjus **„PERŽIŪRA tikrame B2B (nieko neišsaugo)“** robotas eina per tikrą eNEWS,
įveda VIN, atidaro skirtukus, pildo laukus, bet mygtukų, kurie ką nors **įrašo**
(Validate, Išsaugoti ir uždaryti, Confirm, Save, Drukāt), **nespaudžia** – tik apveda
juos raudonai. PDI langas uždaromas neišsaugojus, Excel nežymimas, niekas nespausdinama.
Todėl galima naudoti ir jau padarytas mašinas. Jei peržiūra praeina visas mašinas –
robotas tikrame eNEWS viską randa.

Be peržiūros ir be bandymo robotas prieš pradėdamas dar paklausia „Robotas dirbs
TIKRAME eNEWS… Tęsti?“.

### Pirmą kartą – po vieną

Robotas parašytas pagal nuotraukas, tikrame eNEWS kai kas gali vadintis kitaip.
Pirmą kartą pažymėkite **„Žingsniais“** ir **„Tik pažymėtos eilutės“**, lentelėje
pažymėkite vieną mašiną ir spauskite **Pradėti**: prieš kiekvieną veiksmą robotas
parašys, ką darys, ir lauks **Tęsti**.

Jei kur nors užstringa – **Diagnostika**: Chrome'e eikite per eNEWS langus (VIN
paieška, Akumuliatorius, PDI, Automobilis po „Update“, WBMR), kiekviename spauskite
**Tęsti**, baigę – **Stabdyti**. Aplanką `diagnostika` suarchyvuokite ir atsiųskite.

### Jei sustoja – tęsiama nuo ten, kur baigta

Robotas įsimena (`eiga.json`), kurie kiekvienos mašinos žingsniai jau padaryti:
akumuliatorius, PDI, garantija, failai, kiekvienas atspausdintas lapas. Jei mašina
sustojo (klaida, „Stabdyti“, atsijungimas), kitą kartą daroma **tik tai, ko trūksta** –
niekas neįvedama ir neatspausdinama du kartus. Lentelėje tokia eilutė rodo
„jau padaryta: … – bus tęsiama“. Dešinys pelės mygtukas → **„Daryti iš naujo“**
pamiršta įsimintus žingsnius (tada daroma viskas).

### Jei B2B atjungia

Jei baigiasi B2B sesija ar užsidaro Chrome, robotas nepažymi likusių mašinų klaidomis,
o sustoja ir paprašo prisijungti iš naujo („Tęsti“) – tada tęsia nuo tos pačios mašinos.

### Ataskaita

Pabaigoje robotas skambteli ir parodo suvestinę: kiek atlikta, kiek atidėta ir kodėl,
kiek vidutiniškai užtruko viena mašina. Kiekvienos mašinos laikas įrašomas ir Excel
būsenoje („Atlikta … (2:13)“).

### Seni failai

PDF (`spausdinti`) ir klaidų nuotraukos (`klaidos`), senesni nei 30 dienų, ištrinami
paleidus robotą (Nustatymai → „Kiek dienų saugoti…“, 0 – netrinti).

### Be DI

Robotas – paprasta Python programa: spaudžia mygtukus pagal taisykles. Jis nenaudoja
jokio dirbtinio intelekto, jokių DI paslaugų ar žetonų ir niekur nesiunčia jūsų duomenų.

### Apsaugos nuo klaidų

* prieš darbą – Excel atsarginė kopija (`failas.atsargine-…xlsx`);
* eilutės su klaidomis ar pasikartojančiu kodu / VIN / numeriu nedaromos;
* eNEWS tikrinama, ar atidaryta būtent ta mašina (VIN), ir ar testo rezultatas
  – tos pačios mašinos;
* po išsaugojimo tikrinama, ar eNEWS rodo įvestą numerį ir garantijos datą;
* jau įvestas akumuliatoriaus kodas antrą kartą nevedamas (galima saugiai kartoti);
* išsaugotas failas tikrinamas, ar tai tikrai PDF, prieš jį spausdinant.

### Be lango

`paleisti.bat --vienas --zingsniais`, `paleisti.bat --bandymas` arba `paleisti.bat --diagnostika` – tas pats
komandinėje eilutėje.

## Failai

| Failas / aplankas | Kas tai |
|---|---|
| `paleisti.bat` | paleidimas (pirmą kartą pats įdiegia ko reikia) |
| `langas.py` | valdymo langas |
| `tikrinimas.py` | duomenų ir kompiuterio patikra |
| `nustatymai.py` | numatytieji nustatymai (pakeisti – `nustatymai.json`) |
| `robotas.py` | eNEWS žingsniai |
| `excel_eiles.py` | Excel skaitymas ir spalvinimas |
| `eiga.py` | kurie žingsniai jau padaryti (tęsimui) |
| `spausdinimas.py` | spausdinimas (paprastas / lipnus) |
| `netikras_enews.py`, `bandymas/` | netikras eNEWS bandymui be B2B |
| `chrome_profilis/` | roboto Chrome profilis (prisijungimas), į git nededamas |
| `spausdinti/` | išsaugoti PDF |
| `klaidos/` | ekrano nuotraukos, kai nepavyko |
| `robotas.log` | visas darbo žurnalas |
