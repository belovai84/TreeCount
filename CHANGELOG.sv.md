# Versionshistorik

[Svenska](CHANGELOG.sv.md) | [English](CHANGELOG.md)

## 0.10.3 — stabilitetsbeta

- Behåll kartans position när trädinformation visas eller en markering ändras och informationsraden påverkar kartvyns höjd. Kartan centreras inte om under muspekaren.
- Förbättra plattformsoberoende GUI-tester genom att invänta kartvyns layout och mäta zoomankaret i visningspixlar. Behåll kontrollerna att drag inte skapar träd och att högerklick tar bort vald markering.
- Begär uttryckligen UTF-8 vid textextraktion i PDF-testerna; Windows kan ha en annan standardkodning. Själva rapportgenereringen är oförändrad bortsett från versionsnumret.
- Stabilitetsfixarna klarade GitHub Actions-testmatrisen på macOS, Windows och Linux; sex tester hoppades över på Windows. Fristående paketering och oberoende validering av träffsäkerheten återstår.
- Inga ändringar av RGB-, AI- eller CHM-algoritmer, beroenden, filformat eller offlineflöde.

## 0.10.2 — menyer och oberoende Mac-installation

- Samla öppna/spara, referensräkning och lokal träning under Projekt; metoder under Analys; PDF, bild, CSV och GeoJSON under Export; lager och scrollriktning under Visa. Granskning, område och zoom ligger kvar vid kartan. Detektionsalgoritmer och privat pilotmarkmodell oförändrade.
- Mac-testpaketet installerar egen Python-miljö via Installera TreeCount.command en gång. Start söker aldrig äldre versioner eller v0.3-mappen. CHM-dialogen startar vid aktuell bild.
- Paketkrav genereras från pyproject.toml; misslyckad installation märks inte klar och kan återupptas. Första installation kräver grund-Python och internet, normal lättviktsanalys behöver inte hämta filer eller använda äldre appmappar.
- Regressionstester för oberoende installation/start, tvåspråkiga menyer och tillstånd, syntetiskt RGB-röktest av fristående förhandsbygge. Fristående och full plattformsverifiering återstår.
- Dokumentation: svenska och engelska guider med analysmenyn, alla avancerade metoder, manuella inställningar, installation, träning och export. Ingen ändring av programversion eller analyskod på grund av dokumentationskompletteringen.

- Kandidat för publik beta: MIT-källkod, tvåspråkig dokumentation och godkänt RGB/CHM-utsnitt utan ursprungliga koordinater med separat datatillstånd. Separata Mac- och källkodspaket; inga pilotmodellvikter.

## 0.10.1 — markklassificering (experimentell)

- Ny liten lokal övervakad markmodell, tränad på användarmärkta homogena ytor. Färg, textur och riktning i flera skalor samt litet neuronnät; inga extra paket eller molntjänster.
- Marktyp + kronor kontrollerar röda och gula; stark annan mark kan uteslutas, tveksamma konflikter blir gula. Äldre policyer finns kvar; valfri separat tränad kroncentrummodell.
- Projektmenyn sparar markträningsfiler, tränar/laddar modell och kombinerar kronmodell. Sparade projekt lagrar numeriska modellmetadata.
- Privat testpaket kan inkludera pilotmodell från ett visuellt märkt ortofoto; källkodspaket utesluter privata vikter, bilder och annoteringar. Ingen generell träffsäkerhetsgaranti.
- Rapport förklarar ej tillgängliga höjd-, täthets- och krontäckningsmått på första sidan.

## 0.10.0 — lokal tränad kroncentrummodell (prototyp)

- Lokal träning från fullständigt granskade ytor och oberoende referenser, privata JSON-träningsfiler och kompakt regulariserad RGB-modell i flera skalor. Inga extra beroenden/API/vikter.
- Valfri tränad detektor på vald yta med fysisk dubblettkontroll och ej kalibrerade klasser. 0.9.7 förvald, tidigare metoder kvar.
- Lokal träningsmeny, exakt återställning av referensgräns, modellöppning, modellmetadata i rapport/projekt. Blockerad oberoende utvärdering på byte-identisk träningsbild.
- Test på separat syntetisk bild; ingen verifierad verklig träffsäkerhetsvinst. Integritet och releasekontroller dokumenterade.
- 171 upptäckta tester, 164 godkända, sju överhoppade (Qt/GIS saknades); nytt Qt-röktest kördes ej lokalt.

## 0.9.8 — experimentell lucksökning och guidad gul granskning

- Lokalt anpassad lucksökning med färg/textur, kontroll mot närliggande kandidater i tätare originalutsnitt. Nya gula; befintliga oförändrade.
- 0.9.7 kvar som standard eftersom förbättring inte fastställdes och lucksök tar längre tid. Alla fem RGB-policyer bevaras i projekt.
- Guidad närgranskning av gula med bekräfta, ta bort, hoppa över och lagerstyrning. Inga nya paket/modellhämtningar.
- Privat samma polygon ca 0,421 ha: 150 röda + 55 gula → 150 + 58, tre nya osäkra, inga extra ungefärliga matchningar mot Grok-markeringar.
- 161 tester, 154 godkända, sju överhoppade (Qt/GIS). Mac-GUI behövde test.

## 0.9.7 — detaljgranskning av gula

- 0.9.6 följt av begränsad originalbildsgranskning upp till 5 cm/pixel. Vegetation, form, textur och separation.
- Övergång till rött bara vid ökat stöd, slät icke-vegetation kan bortsorteras, otillräckliga data förblir gula. Ingen tvingad procent, nya centrum eller ändring av ursprungliga röda.
- Tidigare RGB-policyer kvar. Rapporterar granskade/stärkta/borttagna, upplösning och gul andel. Källkod för stärkta fynd i projekt/export.
- Inga nya beroenden; utsnitt max 150 000 pixlar. Privat samma ca 0,457 ha: 126 + 49 → 133 + 42; 175 totalt, sju övergångar till rött, inget borttaget. Inget oberoende facit.
- 152 tester, 145 godkända, sju överhoppade (Qt/GIS). Mac-GUI behövde test.

## 0.9.6 — kronkärnor och oberoende referenser

- Begränsade sammanhängande RGB-kronkärnor, lokal tvådimensionell separation, försiktig dubblettkontroll för överlapp. Röda bevaras utom konstaterade dubbletter, nya gula. Partiella konturer är experimentella, inte hel krontäckning.
- Äldre metoder kvar, ny metod förvald; metrisk GeoTIFF utan CHM väljer lokal RGB.
- Manuella referensfiler och ett-till-ett-jämförelse inom 1,5 m för rött och rött + gult. Inget antalsmål.
- Inga nya paket, arbetsgräns tre miljoner pixlar. Privat samma polygon 110 röda, 39 gula i båda; 32 partiella konturer, ej verifierad träffsäkerhet.
- 145 tester, 138 godkända, sju överhoppade (Qt/GIS). Plattform och verklig georeferens behövde test.

## 0.9.5 — kompletterande RGB-sökning offline

- Bevarar ursprungsmetod; valfri extrasökning med logljus, normaliserad vegetationsfärg inklusive blågrönt, relativ fintextur, kompakthet, centrumavstånd och skiljesignal.
- Alla nya gula; inga påhittade höjd-/kronyte-/poängmått. Inställning, sparad policy, rapportstatistik och CSV-källa.
- Inga nya paket/modeller; mer tid. 134 tester, 127 godkända, sju överhoppade (Qt/GIS). Fem syntetiska tester av mörka kronor, nära texturcentrum, skuggor/rader, bevarad enskild krona, polygon.
- Privat samma ungefärliga yta: 110 + 31 → 110 + 39; ej fältverifierat.

## 0.9.4 — förberedelse inför GitHub

- Export CSV och WGS84 GeoJSON från projektmeny; alla kandidater i aktuell analysyta oberoende av visningslager.
- Okända värden tomma, geografisk export nekas utan georeferens.
- Python-paketmetadata, valfria beroenden, engelsk README, bidragsguide och arbetsflödesmallar för test/bygge.
- Korrigerade versionsetiketter, felmeddelande för saknad optional AI. Oförändrade algoritmer från 0.9.3.
- 129 tester, 122 godkända, sju överhoppade (Qt/GIS), plattformsbyggen och GUI/export återstod.

## 0.9.3

- Experimentell RGB-detektor utan modell för avgränsad metrisk skogsyta.
- Justerbart kroncentrumavstånd, färg/kontrast i flera skalor.
- Befintliga DeepForest- och CHM-flöden kvar.

## 0.9.2 och tidigare

- AI i flera skalor, fokuserad tät skog, projektrensning, zoom/panorering, manuell granskning, höjdsegmentering, rapporter och inventeringspolygoner.
- Se [arkiverad användarguide](docs/legacy-v0.9.3.md) för äldre detaljer.

För siffror och begränsningar, se [historiska valideringar](docs/validation.sv.md).
