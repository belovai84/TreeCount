# Analysmetoder och inställningar — TreeCount 0.10.2

[Svenska](analysis-settings.sv.md) | [English](analysis-settings.md) | [Startsida](../README.sv.md)

## Vilken analys ska jag använda?

| Analysmeny | När passar den? | Krav och begränsningar |
| --- | --- | --- |
| **Automatisk analys (aktuell metod)** (eller **Analysera med aktuella inställningar**) | Normal arbetsgång: öppna underlaget, kontrollera vald metod, kör. Kör igen efter ändrade inställningar. | Detta är ett körkommando, inte en separat detektor. En metrisk ortobild väljer RGB; ett WebODM-projekt med CHM eller tillagd CHM väljer kronsegmentering. En icke-metrisk bild väljer AI i flera skalor. Har du redan bytt metod körs den valda metoden. |
| **Kronanalys (bild)** | Synliga enskilda kronor i metriskt drönarortofoto, även skog och blandade miljöer med tränad markmodell. Rekommenderas för lättviktig offlineinventering utan CHM. | Avgränsa och slutför inventeringsområdet först. Kräver projicerad metrisk GeoTIFF. Analyserar färg, textur och lokala kronstrukturer. Tränad markklassificerare kan minska felmarkeringar på åkrar, vägar och annan mark. Ingen höjd eller fullständig krontäckning beräknas; fel kan förekomma. Kräver inte DeepForest. |
| **Tät skog (AI)** | Jämför resultat i avgränsad tät skog där sammanväxta kronor är svåra att skilja åt. | Avgränsa och slutför området först. Använder DeepForest i flera skalor, samstämmighet, dubblettkontroll och lucksökning. Kräver valfria AI-paket och modellvikter; första installationen/modellhämtningen kan kräva internet. Använder inte CHM, mäter inte höjd och är experimentell. Inte nödvändigtvis mer träffsäker än RGB eller CHM. |

**Exempel:** Med enbart metrisk ortobild, börja med Kronanalys (bild). Vid blandad åkermark och skog, använd Marktyp + kronor (lokal ML) om du har en lämpligt tränad markmodell; annars avgränsa till skog/träd. Med ortobild och korrekt justerad CHM, använd Kronsegmentering med lämplig inventeringsprofil. Vid tät skog, jämför RGB med Tät skog (AI), eller CHM-segmentering om höjddata finns. Använd samma polygon för rättvis jämförelse.

Den privata testversionen kan innehålla en experimentell markmodell tränad på en bild; det publika källkodspaketet innehåller inte modellen eller privata flygbilder. Utan markmodell är Detaljgranskning (0.9.7) förvald RGB-policy.

## Inställningar: välj metod

Öppna **Inställningar → Metod** för de avancerade metoderna. Kör sedan **Analys → Automatisk analys (aktuell metod)** / **Analysera med aktuella inställningar**.

| Metod | Vad den gör | Underlag |
| --- | --- | --- |
| Kronsegmentering | Söker höjdtoppar och segmenterar kronor med höjddata, färg och form. Kan uppskatta höjder och kronytor vid lämpliga data. | Ortobild + CHM (AI-stöd valfritt) |
| AI (flera skalor) | Kombinerar DeepForest-fynd från flera skalor (mål 5, 10, 15 cm/pixel när metrisk). Valfri CHM tillför höjdsegmentering och sammanslagning. | Bild + valfri CHM; AI-tillägg |
| Tät skog (AI) | Fokuserad flerskale-AI (mål 6, 10, 15 cm/pixel när metrisk), samstämmighet och lucksökning. | Bild, vald polygon, AI-tillägg |
| Kronanalys (bild, experimentell) | Lokal kronanalys med färg/textur; välj RGB-policy nedan. | Metrisk GeoTIFF, vald polygon |
| AI + 3D | Kombinerar DeepForest med höjdtoppar och takindikatorer. | Ortobild + CHM; AI-tillägg |
| Hybrid (snabb) | Använder höjdtoppar och grönfärg, med valfritt takfilter; enklare än full kronsegmentering. | Ortobild + CHM |
| 3D | Söker höjdtoppar utan krav på grönfärg; även upphöjda objekt som inte är träd kan räknas. | Ortobild + CHM |
| AI (manuell skala) | DeepForest på bilden med vald skala och rutstorlek, utan CHM. | Bild; AI-tillägg |

CHM betyder kronhöjdmodell (höjd över marken, inte höjd över havet). En DSM ensam är inte en CHM. Höjdanalysens kvalitet beror på överensstämmelse mellan bild och höjdmodell, markmodellens kvalitet och datatäckning. Enbart bild kan inte se dolda stammar under andra kronor eller tillförlitligt mäta höjd.

## Inventeringsprofil och automatiska inställningar

| Inställning | Förklaring |
| --- | --- |
| Inventering: Ungskog (2 m+), Blandad vegetation (5 m+), Mogen skog (10 m+) | Bestämmer utgångspunkt för minsta höjd i höjdbaserade metoder. Välj efter inventeringens syfte, inte bara skogens upplevda ålder. Profilen är inaktiv i metoder utan höjddata. Identifierar inte art eller ålder. |
| Anpassa kroninställningar automatiskt (på från början) | Kronsegmentering anpassar värden kring begränsade standardinställningar från höjd- och färgstrukturen men behåller profilens höjdgräns. Avmarkera för att själv ändra höjd, avstånd, utjämning, grönt, sammanslagning, kronytor och filter. AI i flera skalor med CHM använder egna automatiska höjdinställningar. |

## Höjd- och kroninställningar

Nedan anges initiala värden i gränssnittet; automatisk anpassning eller ett öppnat projekt kan ändra dem. Gråmarkerade fält är inte manuellt redigerbara eftersom de inte är relevanta för aktuell metod eller styrs automatiskt.

| Inställning | Initialt värde / tillåtna värden | Betydelse och effekt |
| --- | --- | --- |
| Höjd (m) | 2; 0,5–80 m | Minsta höjd för giltiga fynd i berörda CHM-metoder. Höj för att bortse från låg vegetation; sänk för mindre träd, men även andra objekt kan då räknas. Enbart bild kan inte tillämpa höjdgränsen. |
| Avstånd (m) | 1,5; 0,5–10 m | Minsta avstånd mellan höjdtoppar. Lägre kan separera närstående toppar men dela en krona; högre minskar dubbla toppar men kan slå ihop intilliggande träd. Inte samma som RGB-kronavstånd. |
| Utjämning (m) | 0,25; 0,25–2 m | Jämnar ut höjdmodellen före toppsökning. Högre dämpar brus men kan sudda bort små eller täta kronor; lägre behåller detaljer men kan skapa falska toppar. |
| Grönt (%) | 25; 0–100 % | Krav på grönfärg i Hybrid och Kronsegmentering. Högre är striktare och kan missa skuggade eller mindre gröna kronor; lägre tillåter svagare vegetationssignal. Inte NDVI eller artbestämning. AI-stöd kan påverka kronklassificeringen separat. |
| Slå ihop toppar (m) | 0,75; 0,1–3 m | Kronsegmentering slår samman närliggande segment om höjdskillnaden i sänkan mellan topparna är tillräckligt liten och övriga villkor uppfylls. Högre slår samman fler toppar; lägre behåller fler men kan dela ett träd. Detta avser höjdskillnad, inte horisontellt avstånd. |
| Min. kronyta (m²) | 2; 0,25–25 m² | Kronsegmentering sorterar bort mindre segment. Höj för att ta bort små fragment; sänk för att behålla små kronor, med risk för brus. |
| Max. kronyta (m²) | 150; 10–500 m² | Större segment blir osäkra i Kronsegmentering; gränsen begränsar också sammanslagning. Höj för breda kronor, sänk för att flagga för stora regioner. Delar inte automatiskt upp alla stora segment i träd. Max måste vara minst lika med min. |
| AI som stöd | Av | I Kronsegmentering kan DeepForest ge extra stöd åt rimliga kronor med svag färgsignal. Kräver AI-tillägget. Ersätter inte CHM och upptäcker inte automatiskt alla missade/dolda träd. |

## DeepForest-inställningar

Tillgängliga när berörd AI-metod används eller AI-stöd är på. AI körs lokalt efter installation och hämtning av modellvikter. AI-poängen är inte en kalibrerad sannolikhet.

| Inställning | Initialt värde / tillåtna värden | Betydelse och effekt |
| --- | --- | --- |
| AI-tröskel (%) | 25; 15–95 % | Poänggräns som påverkar klassificeringen; även övriga kriterier och lägre förslagsgränser gäller. Högre blir striktare (risk för missade/gula träd); lägre ger fler svaga förslag och möjliga fel. |
| AI-skala (cm/pixel) | 10; 5–40 cm/px | Önskad markupplösning för georefererade bilder vid manuell AI, AI + 3D eller AI-stödd kronsegmentering. Lägre cm/px kan bevara mer detalj men kräver mer resurser; högre kan missa små kronor men ger större sammanhang per ruta. Originalbildens upplösning och minnesgränser styr faktisk skala; inga nya detaljer skapas. Flerskale- och tät skog väljer skalor automatiskt. |
| AI-ruta (px) | 600; 400, 600, 800 eller 1000 px | Storlek på de delbilder som skickas till AI i manuella skalmetoder. Större rutor ger mer sammanhang men kräver mer minne; mindre rutor ger mindre sammanhang och kan dela kronor vid kanter. AI i flera skalor och Tät skog använder egna rutstrategier. |
| Min. kronbredd (m, AI-ruta) | 2,5; 0,5–12 m | Endast Tät skog (AI): kriterium för minsta AI-rutbredd, inte uppmätt fysisk kronbredd. Högre filtrerar små förslag och kan missa små träd. Lägre tillåter små kronor och fragment. I icke-metrisk bild används ett relativt kriterium, inte meter. |

## RGB-inställningar

| Inställning | Initialt värde / tillåtna värden | Betydelse och effekt |
| --- | --- | --- |
| Min. kronavstånd (m) | 2,5; 1,5–5 m | Minsta avstånd mellan upptäckta centrum i RGB-analyser. Lägre kan fånga fler täta kronor men riskerar dubbelräkning; högre kan minska dubbletter men också missa riktiga grannar. |
| RGB-policy | Detaljgranskning (0.9.7) utan modell; Marktyp + kronor (lokal ML) om modell finns | Väljer RGB-detektor eller policy nedan. Ändrar inte kravet på metrisk bild och polygon. |

| RGB-policy | Betydelse / användning |
| --- | --- |
| Detaljgranskning (0.9.7) | Standardmetod utan tränad modell för offlinebruk. Kontrollerar svagare förslag i originalbilden och stärker dem bara med ytterligare stöd. |
| Lokal lucksökning (experimentell) | Söker extra underbyggda centrum i luckor; lägger bara till osäkra förslag. Långsammare, ännu ingen verifierad träffsäkerhetsvinst. |
| Kronkärnor (0.9.6) | Uppskattar lokala sammanhängande kronliknande bildregioner och kontrollerar närliggande kandidater. Konturer är inte hela kronytor. |
| Kompletterande sökning (0.9.5) | Extra färg- och texturförslag, särskilt mörkare vegetation; nya förslag är gula. |
| Ursprunglig RGB | Tidig metod utan tränad modell, för jämförelser. |
| Tränad lokal modell (experimentell) | Använder användartränad kroncentrummodell (.tcmodel). Träna med fullständigt granskade egna manuella markeringar. |
| Marktyp + kronor (lokal ML) | Använder tränad markmodell (.tclmodel) för att bedöma RGB-kandidater i sitt sammanhang. Kan kombineras med tränad kroncentrummodell. Användbar i blandad miljö, men kan felaktigt ta bort träd i miljöer modellen inte tränats för. |

Se [markträning](terrain-learning.sv.md) och [kronträning](local-learning.sv.md) för modellträning och validering.

## Byggnadsfilter och visningsalternativ

| Inställning | Förklaring |
| --- | --- |
| Byggnadsfilter (på från början) | Kontrollerar höga, jämna takliknande ytor i berörda höjdbaserade metoder. Blått betyder bortsorterad byggnadskandidat; motstridiga signaler kan bli gula. Inte en generell byggnadsdetektor och inte RGB-markmodellen. |
| Filterstyrka (70 %; 0–100 %) | Högre tolererar fler takliknande former så fler upphöjda ytor kan sorteras som tak; riktiga kronor kan missas. Lägre är mer försiktigt. Avmarkera Byggnadsfilter för att stänga av där det är möjligt; noll styrka är inte nödvändigtvis av. |
| Visa → Visa kronkonturer (på från början) | Visar tillgängliga gränser; RGB-kronkärnor är inte hela kronor. |
| Visa → Visa gula (på från början) | Visar osäkra kandidater. Att dölja dem tar inte bort dem eller utesluter dem från export. |
| Visa → Visa blå (av från början) | Visar bortsorterade byggnadskandidater i berörda metoder. |
| Visa → Visa AI-rutor (av från början) | Visar tillgängliga AI-rutor; inte exakta kronpolygoner. |
| Visa → Omvänd scrollzoom | Vänder zoomriktningen om mus/styrplatta känns omvänd; påverkar inte analysen. |
| Språkknappen (SV/EN) | Växlar svenska/engelska; påverkar inte analysen. |

## Praktisk finjustering

1. Börja med standardvärden. Avgränsa ett representativt område och spara exakt gräns/projekt.
2. Kör lämplig metod. Granska gula och röda kryss, ta bort felaktiga fynd och lägg till missade synliga kronor.
3. För små/täta kronor, prova mindre avstånd (eller mindre AI-rutbredd där relevant). Vid flera markeringar på samma krona, prova större avstånd eller högre toppsammanslagning i lämplig metod. Gör små ändringar, inte ändringar mot ett önskat antal.
4. Spara ursprungligt korrigerat projekt innan ny analys. En ny analys ersätter manuella ändringar efter bekräftelse. Jämför en parameter i taget med samma polygon och oberoende manuell referens.
5. Högre antal, färre gula eller likhet med en annan AI är inte bevis på bättre träffsäkerhet. Rött = starkare kandidat, inte verifierad stam; gult = behöver granskas; blått = bortsorterad byggnadskandidat. Felmarginal ej kalibrerad. Saknade höjder, täckning eller arealvärden redovisas som otillgängliga, inte som noll.

[Tillbaka till svensk README](../README.sv.md) | [English settings guide](analysis-settings.md)
