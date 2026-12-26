# TreeCount

[Svenska](README.sv.md) | [English](README.md)

**Lokal trädinventering från drönarortofoton.**

TreeCount är ett experimentellt skrivbordsprogram på svenska och engelska för att hitta synliga trädkronor, granska markeringar och skapa inventeringsrapporter. Grundfunktionerna fungerar utan QGIS, insticksprogram, molnkonto eller API-nyckel.

**Version 0.10.3 — kandidat för publik beta.** Trädantal är uppskattningar av synliga kronor, inte fältverifierade stamantal.

## Funktioner

- Öppna ortofoton eller WebODM-projekt.
- RGB-kronanalys utan tränad modell i ett avgränsat skogsområde på metrisk GeoTIFF. Offline, utan hämtade AI-vikter eller PyTorch. Söker skuggade/blågröna kronor och texturtoppar, uppskattar begränsade sammanhängande kronkärnor och kontrollerar närliggande kandidater. Detaljgranskning av osäkra kandidater använder utsnitt ur originalbilden med upp till 5 cm/pixel. Flera bildsignaler och separation från konkurrerande kandidater krävs för att stärka ett fynd; tveksamma fynd förblir gula. Valfri experimentell lucksökning kontrollerar ytterligare kandidater med lokalt anpassade kronskalor; de nya förslagen förblir gula. Inga extra paket utöver grundinstallationen.
- Valfri liten tränad markmodell (trädkronor, gröda, gräs/öppen mark, byggd yta och vatten). Bedömer både röda och gula kandidater i sitt sammanhang. Kan använda en separat tränad kroncentrummodell för att skapa förslag. Se [markträning](docs/terrain-learning.sv.md).
- Valfri experimentell lokalt tränad RGB-kroncentrummodell med fullständigt granskade egna markeringar. Inga externa modeller eller extra paket; se [lokal träning](#lokal-träning-v0100-experimentell).
- Höjdbaserad kronsegmentering med valfri kronhöjdmodell (CHM); möjlighet att skapa CHM från lämpliga DSM/DTM-data eller punktmoln.
- Valfri lokal DeepForest-analys i flera skalor och ett fokuserat läge för tät skog. Första modellhämtningen kan kräva internet.
- Avgränsa inventeringsområdet, zooma, dra kartan, bekräfta, lägg till och ta bort kandidater. Granska gula visar kandidater i närbild och låter dig bekräfta, ta bort eller lämna dem osäkra.
- Spara, öppna och rensa projekt utan omstart.
- Exportera PDF-rapport, markerad PNG, CSV-tabell eller georefererade GeoJSON-kartpunkter.

## Kom igång (Mac-testpaket)

1. Packa upp hela ZIP-filen; behåll appen och installationskommandot tillsammans.
2. Dubbelklicka första gången på **Installera TreeCount.command**. Installationen hittar en grundinstallation av Python 3.11–3.13 (3.12 rekommenderas) från Homebrew eller python.org och installerar grundpaketen i en egen miljö per processorarkitektur under `~/Library/Application Support/TreeCount/`. Installera vid behov Python via [python.org](https://www.python.org/downloads/macos/) först.
3. När det står KLART / READY, öppna **TreeCount.app**. RGB- och CHM-analys fungerar sedan offline, utan äldre TreeCount-versioner. Installationen hoppar över hämtning om miljön redan är förberedd.
4. Öppna bilder/projekt under **Projekt**, välj metod under **Analys**, välj PDF, PNG, CSV eller GeoJSON under **Export**. **Visa** innehåller kartlager och omvänd scrollzoom. **Inställningar** visar avancerade reglage.

Se [Installationsguide](INSTALLERA.md) för felsökning. Mac-ZIP med inbyggda programfiler behöver grund-Python och internet en gång. Det är inte en fristående eller notariserad Mac-distribution. De förberedda PyInstaller-byggena ska inkludera Python men behöver verifieras på målplattformarna före release.

## Installation från källkod

GitHubs automatiska källkodsnedladdning innehåller inte de genererade programfilerna i Mac-appen. Använd Mac-ZIP eller följ källkodsinstallationen nedan.

Använd helst Python 3.12 i en ny virtuell miljö. Paket hämtas vid installation; RGB och CHM behöver sedan inte internet.

**macOS / Linux**

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
python treecount_v09.py
```

**Windows (PowerShell)**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe treecount_v09.py
```

Installera vid behov `".[ai]"` (DeepForest) eller `".[pointcloud]"` (punktmoln) med miljöns Python/pip. DeepForest är betydligt tyngre än RGB-motorn och kan behöva hämta modellvikter. Tilläggen ingår inte i föreslagna lättviktiga fristående byggen.

## Vilken analys ska jag använda?

| Analysmeny | När passar den? |
| --- | --- |
| **Automatisk analys (aktuell metod)** | Normal start: kör aktuell metod. Vid nyöppnat metriskt ortofoto väljs RGB; ett WebODM-projekt med CHM väljer kronsegmentering. Kontrollera vald metod före analys. |
| **Kronanalys (bild)** | Synliga kronor direkt från metrisk ortobild utan CHM eller DeepForest. Med lämplig lokal markmodell särskilt användbar i blandad miljö. |
| **Tät skog (AI)** | Experimentell DeepForest-jämförelse i avgränsad tät skog där kronor växer ihop. Kräver valfria AI-paket och modellvikter. |

**[Analys- och inställningsguide](docs/analysis-settings.sv.md)** för samtliga åtta avancerade metoder, alla manuella reglage, initiala värden och intervall, effekten av höjning/sänkning, samtliga RGB-policyer och exempel. [English guide](docs/analysis-settings.md).

Se [testbilder och integritet](docs/examples.sv.md) för ett reproducerbart syntetiskt ortofoto + CHM-exempel och det godkända verkliga RGB/CHM-testexemplet.

## Inventera med enbart ortofoto

1. Öppna en projicerad metrisk GeoTIFF.
2. Klicka **Avgränsa område**, klicka ut hörnen och slutför polygonen.
3. Välj **Analys → Kronanalys (bild)**. Den behöver inte det valfria AI-tillägget. Marktyp + kronor (lokal ML) är förvald om en lokal förhandsmodell finns. Annars är Detaljgranskning (0.9.7) förvald. Ladda tränad markmodell via Projekt → Lokal träning för att använda markklassificering. I Inställningar kan du välja Lokal lucksökning (experimentell), Kronkärnor (0.9.6), Kompletterande sökning (0.9.5) eller Ursprunglig RGB för jämförelser på exakt samma polygon och avstånd. Luckanalysen gav ingen konstaterad träffsäkerhetsvinst i det privata testet och tar längre tid. Kronkärnans kontur är bara en sammanhängande bildstruktur; vissa punkter saknar kontur. Ingen kronyta, krontäckning eller höjd mäts av RGB-metoden. En metrisk GeoTIFF väljer automatiskt RGB när den öppnas.
4. Rött kryss = starkare kandidat, gult = svagare kandidat, blått = bortsorterad byggnadskandidat i berörda metoder.
5. Granska och korrigera fynden. Dra för att panorera, scrolla eller använd +/− för att zooma. Klicka **Granska gula** för att gå igenom varje osäker kandidat. När dialogen stängs bevaras ändringar i aktuell analys; spara projektet för att behålla dem på disk.
6. Exportera rapport eller använd **Export → Kandidater (CSV)** / **Kartpunkter (GeoJSON)**.

Välj **Projekt → Rensa analys** för ny analys med samma underlag. Välj **Nytt projekt / rensa projekt** för ett annat projekt.

## Validera mot oberoende manuella markeringar

1. Öppna en metrisk ortobild och avgränsa en liten skogsprovyta innan automatisk analys. Alternativt, rensa tidigare analys under Projekt → Rensa analys, som behåller bild och polygon. Kopiera inte tidigare detektioner.
2. Zooma in och markera själv centrum på varje synlig krona inom ytan (klick för att lägga till, högerklick för att ta bort). Undvik att räkna osynliga eller otydliga undertryckta träd; använd gärna en annan granskare.
3. Välj **Projekt → Referensräkning → Spara manuell referensräkning** och spara en privat .tcref-fil.
4. Behåll exakt polygon. Kör Kronanalys (bild) och bekräfta att de manuella markeringarna ersätts. Ändra inte resultatet före jämförelsen.
5. Välj **Projekt → Referensräkning → Jämför med manuell referens** och öppna filen. Dialogen visar träffar, falska kandidater, missade referenser, precision, återkallning (recall) och F1 för röda respektive röda + gula. Matchningen är ett-till-ett med fast tolerans 1,5 m och största möjliga antal matchningar. Inte en kalibrerad felmarginal.
6. Upprepa med äldre RGB-policyer på samma yta, avstånd och referens. Spara projektet för att senare återställa polygonen.

Referensen är bunden till bildens fingeravtryck, dimensioner och polygon. Publicera aldrig privata referenser utan tillstånd. Resultat mäter överensstämmelse med mänskliga krontolkningar i denna yta, inte osynliga stammar eller generell träffsäkerhet.

Se [valideringsnoteringar på svenska](docs/validation.sv.md) och de ursprungliga detaljerade testnoteringarna: [lucksökning](docs/rgb-gap-validation.md), [detaljgranskning](docs/rgb-review-validation.md) och [kronkärnor](docs/rgb-cores-validation.md).

## Export och tolkning av data

CSV innehåller alla kandidater i aktuell inventeringsyta, även dolda gula och blå. Klasser: `tree`, `uncertain`, `building`. ID tilldelas vid varje export, inte permanenta träd-ID:n. Pixelkoordinater avser originalbilden. Longitud/latitud ingår vid användbar affin georeferens; annars tomma celler. GeoJSON exporterar geografiska **punkter** (inte kronpolygoner) i WGS84 longitud/latitud och nekas vid bild utan giltig georeferens. Höjder, kronytor och modellpoäng är tomma/null om uppgifter saknas. Modellpoäng är inte kalibrerade sannolikheter. Kroncentrum är inte inmätta stamlägen.

Metrisk GeoTIFF krävs för areal och meterskalad RGB-detektion. Utan CHM saknas höjd och höjdgränser. En RGB-bild ger inte trädhöjd. Synliga kronor kan felaktigt slås ihop eller delas; dolda träd under högre vegetation kan inte räknas tillförlitligt. Förväxling med byggnader, grödor och skuggor är möjlig. Träffsäkerhet och felmarginal ej kalibrerade. Vid otillräcklig datatäckning döljs arealbaserade nyckeltal. En inventering med enbart osäkra kandidater betyder inte noll träd.

Projektfiler refererar till originalraster i stället för att bädda in dem. Behåll filerna på plats. Originalbilder, verkliga koordinater och privata modellvikter ingår inte. Det lilla godkända testutsnittet använder ett fiktivt metriskt nät. GeoJSON från det testutsnittet visar inte en verklig plats.

## Licens

Källkod och dokumentation: [MIT](LICENSE). Det godkända [testexemplet](examples/forest-demo/README.md) har [separat användningstillstånd](examples/forest-demo/LICENSE.txt) enbart som TreeCount-testdata. Inga privata modellvikter distribueras.

## Utveckling

```sh
python -m pip install .
python scripts/sync_legacy_bundle.py
python -m unittest discover -v
```

Mac-teststartaren innehåller genererade kopior av Python-modulerna i roten. Ändra inte kopiorna. Källkodspaketet utesluter dem; återskapa med skriptet ovan. Stabilitetsfixarna inför version 0.10.3 har klarat [GitHub Actions-testmatrisen](https://github.com/belovai84/TreeCount/actions/runs/51963042220) på macOS, Windows och Linux. Ett manuellt startat arbetsflöde bygger ett fristående paket och röktestar den paketerade körbara filen med syntetisk metrisk bild. Det fristående förhandsbygget är fortfarande inte verifierat. Se [paketering](docs/packaging.sv.md) och [versionshistorik](CHANGELOG.sv.md). För bidrag se [CONTRIBUTING.sv.md](CONTRIBUTING.sv.md).

## Status och plan

- Samla oberoende manuellt märkta provytor i flera skogstyper. Träna den lokala modellen och jämför med tidigare RGB-detektor på separata flygdata. Ingen konstaterad träffsäkerhetsvinst ännu.
- Validera separation av täta, sammanväxta och mörka kronor. Behåll manuell granskning.
- Testa fristående offlinebyggen på faktiska Mac-, Windows- och Linux-datorer.
- Verifiera beroendelicenser och rättigheter innan distribution av fristående binärer eller modellvikter.
- Lägg endast till valfri nätbaserad detektor om det önskas. Grundflödet måste förbli offline.

Den äldre svenska guiden finns arkiverad i [docs/legacy-v0.9.3.md](docs/legacy-v0.9.3.md). 

## Lokal träning (v0.10.0, experimentell)

TreeCount kan träna en liten lokal kroncentrummodell med fullständigt granskade provytor. Detta är en regulariserad RGB-klassificerare i flera skalor, inte ett djupt neuronnät eller en förtränad Gemini/Grok-modell. Inga extra paket/hämtningar. Träning och analys kör lokalt; v0.9.7-policy finns kvar. Separat tränad markmodell kan kombineras med kroncentrummodellen.

1. Öppna detaljerad metrisk GeoTIFF och avgränsa yta. För oberoende referens: rensa tidigare analys, markera alla synliga kronor och spara manuell referens. Alternativt korrigera en hel inventering: granska alla röda/gula, ta bort fel och lägg till alla missade synliga kronor.
2. Under **Projekt → Lokal träning**, skapa träningsdata från manuell referens eller fullständigt granskad inventering. Spara privat .tcdata. Minst 20 märkta kronor krävs som funktionsgräns; verklig träffsäkerhet kräver mycket mer varierade data.
3. Välj **Träna lokal kronmodell**, välj träningsfilerna och spara .tcmodel (JSON). Modellen innehåller numeriska parametrar, inte originalbilder. Inga privata modeller ingår i GitHub-paketet. Privat testpaket kan inkludera en markmodell från visuellt märkta exempel från en bild.
4. Öppna ett annat ortofoto, avgränsa ytan, öppna Inställningar och välj **Tränad lokal modell (experimentell)** som RGB-policy. Kör Kronanalys (bild), välj därefter modellfil.
5. För oberoende utvärdering: markera en annan bild från en annan flygning innan du visar prediktioner. **Projekt → Referensräkning → Öppna referensområde (utan kryss)** återställer exakt yta. Kör gamla och nya metoder på samma avstånd och jämför med referens. Den tränade metoden blockerar oberoende referensutvärdering på byte-identiska träningsbilder, även om de döpts om.

Läs [lokal träning](docs/local-learning.sv.md) för begränsningar, kommandoradsanvändning, dataskydd och releasekrav. Använd inte råa Gemini/Grok-markeringar som träningssanning eller publicera tredje parts resultat utan att först kontrollera rättigheterna. Använd egna oberoende granskade markeringar.
