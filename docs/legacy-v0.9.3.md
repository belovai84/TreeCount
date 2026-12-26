# TreeCount v0.9.3 – lokal kronanalys från ortofoto

## Start på Mac

Packa upp ZIP-filen i Downloads. Behåll `~/Downloads/TreeCount-v0.3/.venv` och dina tidigare höjdmodeller. Dubbelklicka på **TreeCount.app** i den nya mappen. Koden ligger inuti apppaketet (samma startmetod som v0.6.1). Startaren använder din befintliga Python-miljö, inte en komplett signerad fristående app. Vid behov kan du starta så här:

```bash
cd ~/Downloads/TreeCount-v0.9.3
~/Downloads/TreeCount-v0.3/.venv/bin/python treecount_v09.py
```

Inga nya bibliotek behövs om v0.6.1 och installationen av `laspy lazrs` fungerar. Startfel loggas i `~/Library/Logs/TreeCount.log`.

## Nytt i v0.9.3 – Kronanalys (bild)

- Öppna en metrisk GeoTIFF, avgränsa ett skogsområde och klicka **Kronanalys (bild)**. Läget är helt lokalt, kräver ingen CHM, DeepForest, ny modell, API-nyckel eller nätanslutning. Den gamla AI-motorn är kvar som alternativ.
- Analys av relativ ljusstruktur på fem storleksskalor, lokal färg, textur och ungefärlig rundhet. Närliggande toppar undertrycks med ett faktiskt centrumavstånd (2,5 m som standard, justerbart från 1,5 till 5 m). Ingen målsiffra för trädantal finns inbyggd.
- Röda kryss har starkare bildstöd, gula är svagare. Det är experimentella kandidater – inte uppmätta eller verifierade träd. Ingen höjd, kronyta, AI-poäng eller kalibrerad felmarginal påstås. Träd under andra kronor kan inte ses; ljusa grenar kan överräknas och mörka kronor missas. Granska markeringarna innan rapportering.
- Bilden resamplas lokalt till cirka 10 cm/pixel eller grövre vid större områden (högst cirka 3 miljoner analysbildpixlar). För stora eller grovupplösta områden får användaren välja ett mindre/detaljerat område. Ny analys krävs om polygonen ändras.
- Test på användarens verkliga ortofoto (14275 × 12017, cirka 2 cm/pixel), med approximativt återskapad 0,296 ha avgränsning: 85 starkare och 33 svagare kandidater, 118 totalt, 66 närliggande toppar undertryckta. 8,6 sekunders analys i testmiljön, exklusive bildöppning. Inte jämfört med verifierade individuella träd: träffsäkerhet okänd.
- Gemini är inte integrerat; molnanalys måste vara ett separat frivilligt läge om det tillkommer. Inget bildmaterial skickas och användarens ortofoto ingår inte i ZIP-filen.
- English: **Crown analysis (RGB)** is a fully offline, experimental option for a selected forest region on a detailed metric GeoTIFF. It uses multi-size compact brightness responses, vegetation and texture with adjustable minimum centre spacing. It does not infer actual heights or crown outlines, and does not provide verified counts. Existing modes remain available.

## Nytt i v0.9.2 – kronfilter för tät skog
- Samma knapp **Tät skog (AI)**, men riktad RGB-analys i 6/10/15 cm/px (där det finns tillräcklig originalupplösning).
- Minsta kortsida av en AI-ruta är 2,5 m som standard på ett metriskt ortofoto; ändras under Avancerade inställningar → Min. kronbredd. Detta är inte en mätning av faktisk kronbredd. På en bild utan känd skala används en relativ gräns istället.
- Mellanskalan förankrar trädkronorna. Små rutor inuti större kronrutor behandlas som misstänkta fragment, inte som oberoende stöd. Geometriskt jämförbara rutor slås ihop. Breda rutor som täcker flera redan särskilda kronor undertrycks.
- Enbart bild. Rött kräver stöd av flera olika skalor eller en stark enskild referensdetektion med bra bildstöd. Svaga enstaka fynd sorteras bort.
- Upp till 16 förskjutna 600 px-rutor per faktisk extrasökningsskala (upp till två skalor). Nya gula fynd måste ha stöd i båda skalorna, om två är möjliga; med bara en faktisk skala krävs en stark enskild detektion. Ingen gräns baserad på ett önskat totalantal träd.
- Testa samma polygon. Undertryckta rutor rapporteras i statusfältet, inte som antal borttagna verkliga träd. Modellen är inte kalibrerad mot manuellt räknade träd; filter kan även missa små eller överlappande riktiga kronor.
- Om en CHM har valts används den inte i Tät skog (AI). Inga nya Python-paket. Tidigare TreeCount-projekt kan öppnas och analyseras om.

## Nytt i v0.9 — AI i flera skalor

- Öppna ett ortofoto (eller ett WebODM-projekt utan befintlig CHM) och klicka **Automatisk analys**. Det nya läget AI (flera skalor) väljs automatiskt. Projekt med CHM behåller det tidigare automatiska kronsegmenteringsläget; välj AI (flera skalor) under Avancerade inställningar för att prova den nya kombinationen med höjddata.
- AI:n analyserar målskalorna **5, 10 och 15 cm/pixel** med rutor på 800 px och 25 % standardtröskel. Faktiska skalor visas: minnesgränsen är cirka 20 miljoner analysbildpixlar och ingen artificiell uppskalning görs. Om två skalor ger samma pixelmått körs bara en passering. Bilder utan metrisk georeferens analyseras i tre relativa bildskalor utan att påstå en markupplösning. AI-poängen är inte sannolikheter.
- Resultat från olika skalor sammanförs i originalbildens koordinater. En bred grövre detektionsruta får inte slå ihop flera redan urskilda fina kronor. Färg (grönandel), lokal luminanstextur och kompakt vegetation/kronform används som kompletterande stöd. Svagt eller motstridigt stöd blir gult; upprepade detektioner med bra bildstöd kan stödja klassificering, men poäng summeras aldrig. Inga verkliga kronkonturer eller höjder tillverkas ur bilddata.
- Med CHM använder samma läge dessutom kronsegmentering och höjdstöd. Kronsegmenten behålls, AI-rutor som överlappar flera segment räknas inte som nya träd, och osäkra konflikter granskas. En bildkandidat utanför höjdmodellens täckning behålls som gul. Höjdprofil gäller bara med CHM. Öppna CHM finns under Avancerade inställningar.
- Tidigare **AI (manuell skala)**, Kronsegmentering, AI + 3D, Hybrid och 3D finns kvar. För jämförelse med v0.8.1: välj manuell AI, 25 %, 5 cm/pixel och 800 px. Första analysen kan ta längre tid än tidigare, men modellen återanvänds mellan skalorna och detektionerna cachas lokalt i sessionen.
- Programmet och PDF-rapporten skiljer på sannolika träd och osäkra kandidater. Om bara gula kandidater finns i avgränsningen visas inte ett missvisande 0 träd/ha. Tätheten avser sannolika träd, inte det verkliga totalantalet. Utan CHM kan trädhöjd/höjdgränser inte bedömas; höjdprofiler inaktiveras i bildläget.
- **Projekt → Nytt projekt / rensa projekt** tömmer hela arbetsytan efter bekräftelse. **Projekt → Rensa analys** behåller bild, CHM och avgränsning, men tar bort kryss och analyscache. Källfiler ändras aldrig av rensningen. Spara en projektfil först om du vill behålla markeringar. Sedan kan samma ortofoto öppnas på nytt utan att stänga appen.

English: Image-only projects default to multi-scale AI (5/10/15 cm per pixel targets, 800 px tiles, 25% score threshold), with no invented physical scale for ordinary images. Actual distinct inference sizes may be limited by source resolution and memory. Fine crowns are preserved when a wider coarse box bridges them; texture, vegetation and compactness provide experimental classification support. Optional CHM adds height-based segmentation and evidence. A review-only selection has no numeric tree density. Project → New project / clear project empties workspace; Clear analysis keeps inputs and boundary but discards detections/cache. No new dependencies are required. The model and heuristics still need testing on real survey data; the accuracy is uncalibrated.

## Nytt i v0.8.2

- Håll vänster musknapp nedtryckt och dra för att flytta kartan när den är inzoomad. Musens mittknapp fungerar också för dragning.
- Ett kort vänsterklick lägger till, väljer eller bekräftar ett träd först när musknappen släpps. Högerklick tar bort ett kryss. Vid dragning utförs ingen redigering, även om pekaren återvänder till startpunkten.
- Under **Avgränsa område** fungerar samma dragning; endast ett kort klick skapar ett nytt hörn och ett kort högerklick ångrar det senaste.
- Inga ändringar av trädräkningsmotorn, analysinställningarna, rapportens innehåll (utöver version) eller projektformatet.

English: Hold the left mouse button and drag to pan a zoomed map. Middle-button drag is also supported. A short click edits a tree or polygon corner only on release. Dragging, including returning to the starting point, never creates a marker. Right click removes; right drag never deletes. The detection engine remains unchanged.

## Nytt i v0.8.1

- Zoom med scroll: vertikala pixeldeltan från styrplatta och vertikala vinkeldeltan från mushjul hanteras var för sig. Nollhändelser, horisontella händelser och efterföljande tröghet ignoreras.
- **− / +** bredvid Avgränsa område zoomar ut/in; scroll zoomar mot pekaren. Nypzoom stöds via Qt:s native magnification-händelser när systemet levererar dem. Med kartan i fokus kan du också använda +, − och 0 (Anpassa vy).
- Under **Avancerade inställningar → Omvänd scrollzoom** kan du vända riktningen om macOS scrollinställning känns bakvänd. Valet sparas lokalt. Det påverkar inte zoomknapparna eller nypzoom.
- Lägsta zoom är nära Anpassa vy, oberoende av ortofotots pixelstorlek. Därmed kan bilden inte krympa till en liten prick genom scroll. Om fönsterstorlek eller inställningspanel ändrats, klicka Anpassa vy för att passa kartan igen.
- Trädräkningsmotor, geodatafunktioner, projektformat och PDF-innehåll är oförändrade från v0.8 (rapportens versionsnummer uppdaterat). Ingen ny Python-miljö krävs.

English: Wheel/pixel events now use signed vertical movement only; zero, horizontal and inertial events are ignored. Use −/+ beside Draw area, native pinch where supported, or keyboard +/−/0 with the map focused. Advanced settings → Reverse scroll zoom stores a preferred scroll direction. Fit view restores the full map. Detection and project format are unchanged.

## Normal användning

1. Välj **Öppna WebODM-projekt**, mappen `~/Downloads/3d` eller `~/Downloads/3d/all`. Ortofotot hittas automatiskt.
2. Välj vad du vill inventera. Ungskog börjar vid 2 m, Blandad vegetation vid 5 m, Mogen skog vid 10 m. Dessa är valbara praktiska förinställningar, inte skogliga definitioner. Höjdgränsen är en uppskattad trädhöjd. Automatik justerar avstånd, sammanslagning och minsta kronyta inom begränsade intervall efter gröna höjdtoppar i scenen. Välj Mogen skog för att jämföra med v0.7-testet med 136 sannolika träd.
3. För att jämföra höjdbaserad analys, välj Kronsegmentering under Avancerade inställningar och klicka på **Automatisk analys**. För första jämförelsen, välj samma `~/Downloads/TreeCount-v0.3/testdata/chm.tif` som tidigare. För att prova den nya höjdmodellen, välj **Skapa CHM från projektet** och spara under ett nytt namn (förslaget `treecount_chm.tif`). Om en CHM redan är vald, öppna projektet på nytt eller välj CHM under Avancerade inställningar. Projektimport söker automatiskt efter `chm.tif` och standardnamnet `treecount_chm.tif`. Källdata skrivs inte över.
4. Röda kryss är sannolika träd. Gula kandidater granskas, blå är bortsorterade byggnadskandidater. Klicka på rött kryss för att se uppskattad individuell höjd och kronyta. Vänsterklick på tom plats lägger till ett träd, vänsterklick på en synlig gul/blå kandidat bekräftar trädet. Högerklick nära kryss tar bort det. Manuell tilläggspunkt saknar kronyta/höjd om ingen mätning finns. Scroll zoomar.
5. Spara PDF eller PNG. **Projekt → Spara projekt** sparar analysen, inställningarna, markeringar och manuella ändringar till en `.treecount`-fil. **Projekt → Öppna sparat projekt** läser in den igen utan att analysera om. Projektfilen refererar till originalortofotot och CHM, så behåll dem på samma plats och ändra dem inte (filstorlek och ändringstid kontrolleras). Källrastren bäddas inte in.

### Nytt i v0.8

- Klicka **Avgränsa område**, klicka hörnen på kartan och sedan **Slutför område**. Högerklick ångrar senaste hörn medan du ritar. Escape eller Avbryt avbryter ritningen. **Rensa område** visar hela bilden igen.
- Träd räknas när deras kryss är inom eller på gränsen. Analysen körs fortfarande på hela bilden; inga kandidater raderas när du avgränsar eller rensar.
- Vid klick på rött kryss visas den valda kronan med vit kontur (vit ring om kontur saknas).
- För projekterad GeoTIFF i meter beräknas plan inventeringsyta, träd per hektar och uppskattad karterad krontäckning inom gränsen. Täckningen beräknas utan dubbelräkning av överlappande kronor, även kronfragment från träd vars kryss ligger utanför. Träd utan konturer bidrar inte till täckningen; summerad kronyta är hela uppmätta kronor med kryss inom området, inte den klippta ytans union.
- Datatäckningen kontrolleras på ett samplat rutnät med ortofotots mask, svarta RGB-pixlar som möjlig nodata och eventuell använd CHM. Om datatäckningen är lägre än 98 % eller inte går att kontrollera visas inte träd/ha och krontäckning. Bild utan metrisk georeferens får inga hektarvärden. Ingen avgränsning innebär inga arealbaserade nyckeltal. Arean är plan projekterad area, inte terrängens lutande yta. Krontäckning och datatäckning är uppskattningar från ett rutnät (minst ungefär 0,25 m, grövre för stora områden). Felmarginal är inte kalibrerad.
- **Projekt → Projektuppgifter** låter dig ange namn och inventeringsdatum (standard är filnamn och dagen bilden öppnades, inte drönarfotots datum). PDF-rapporten har två A4-sidor med logotyp, karta, nyckeltal, höjdhistogram, analysinställningar och begränsningar. Projektuppgifter och gräns sparas i samma .treecount-format, och äldre projekt går att läsa.
- Trädräkningsmotorn, kronsegmenteringen, AI-modellen och profilerna är oförändrade från v0.7.

I Avancerade inställningar kan du stänga av automatisk anpassning och ställa in egen minsta höjd (0,5–80 m), avstånd, utjämning, grönandel och kronytor. Tidigare lägen AI + 3D, Hybrid, 3D, AI finns kvar. Kronsegmentering accepterar nu även träd över 35 m; kandidater över 100 m blir gula för kontroll och höjden klipps inte till 50 m. Ingen verklig maximal trädhöjd härleds från dessa granskningsgränser. Mogen skog använder samma 10 m-tröskel som användarens tidigare test, men automatiken kan ge något andra övriga inställningar. Kronkonturer avser uppskattad förhöjd kronyta och kan förändras när höjdtröskeln ändras. Ingen kalibrerad felmarginal ännu.

## Höjdmodell från WebODM

- Finns DSM och DTM används DSM minus DTM, på gemensamt rutnät. Samma undersökning och höjddatum krävs.
- Finns ett komplett LAS/LAZ-punktmoln med tillräckligt täckande klass-2-markdata används dessa först. LAS/LAZ kräver `laspy`/`lazrs` och georefererat punktmoln i meter.
- Om markklassning saknas eller täckningen är för dålig försöker v0.7 i stället **uppskatta terräng från oklassificerat punktmoln**. Programmet rasteriserar högsta och lägsta observerade ytor, filtrerar isolerade låga avvikelser och avlägsnar upphöjda ytor genom successivt större morfologiska öppningar på en grövre markyta. Kvarvarande låga ankare trianguleras till en uppskattad terrängmodell. Interpolation över stora luckor begränsas; för dålig täckning ger ett fel i stället för en fullständig höjdmodell. Punktmolnets klasskoder ändras inte.
- **Viktigt:** detta är en experimentell markuppskattning och kan inte få fram mark som saknas i fotogrammetridatan. Tät skog och branta sluttningar kan ge systematiska höjdfel även när täckningsmåttet är högt. Täckningsmåttet visar interpolationsstöd, inte korrekthet. Kontrollera resultatet mot din befintliga CHM. Den valda metoden skrivs i CHM-metadata, visas i programmet och anges i PDF-rapporten.
- Om v0.6.1 inte redan har LAS-biblioteken installerade, kan de installeras i den gamla miljön med `~/Downloads/TreeCount-v0.3/.venv/bin/python -m pip install laspy lazrs`. För befintlig CHM behövs inte dessa.

## English quick start

Extract the complete folder and double-click TreeCount.app. Open the WebODM project, choose Young trees (2 m+), Mixed vegetation (5 m+) or Mature trees (10 m+), then Automatic analysis. Choose existing CHM for comparison or create a new CHM. Unclassified cloud terrain estimation is experimental: hidden ground cannot be recovered reliably. Click a red cross to inspect measurements. Use Project → Save project to retain results, original file references and edits. The flag switches language. Draw area → click corners → Finish area; right click undoes the last corner while drawing. Clear area restores the full image. Clicking a red cross highlights its crown in white. Project → Project details sets the report name and inventory date. Metric projected GeoTIFFs support hectares, tree density and approximate union canopy coverage for a selected boundary, provided at least 98% of sampled data is valid. The two-page PDF includes a map and height histogram. Existing v0.7 detection logic is unchanged. No new packages are needed for existing CHM analysis.

## Tests

```bash
cd ~/Downloads/TreeCount-v0.9.3
QT_QPA_PLATFORM=offscreen ~/Downloads/TreeCount-v0.3/.venv/bin/python -m unittest discover -v
```

116 tests passed and 6 were skipped in the local test environment. The new RGB engine was also run on the original user-provided GeoTIFF with its verified ground resolution passed into the engine because rasterio is not installed here. The Mac Qt interface, rasterio metric resolution loading and actual DeepForest inference still need testing on Mac. This is a source archive with a launcher using the existing Python environment, not a fully signed standalone app. No survey imagery included.
