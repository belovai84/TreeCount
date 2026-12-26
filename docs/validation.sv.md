# Validering av RGB-metoderna — historiska utvecklingstester

[Svenska](validation.sv.md) | [English](validation.md) | [Startsida](../README.sv.md)

Detta är en sammanställning av utvecklingstester, inte en oberoende träffsäkerhetsstudie. De ursprungliga detaljerade testprotokollen (länkade nedan) arkiveras på engelska. Privata bilder och polygonkoordinater ingår inte i källkodspaketet.

## Kompletterande sökning (0.9.5)

Se [ursprungligt testprotokoll](rgb-validation.md). Tillägget använder logaritmisk ljusstyrka, vegetationsfärg, relativ textur och kompakta bildsvar i flera fysiska skalor. Närliggande förslag behöver separationssignal; slät skugga är inte tillräcklig. Äldre klassificeringar förblir oförändrade och nya förslag gula. Max tre miljoner samplade bildpunkter. Syntetiska tester omfattade mörka blågröna kronor, närliggande mörka texturtoppar, släta skuggor/radmönster, en bred krona och avgränsning.

Privat samma ungefärliga skogsyta 0,304 ha, minsta avstånd 2,5 m, arbetsupplösning 10,01 cm/pixel. Metrisk skala skickades direkt till motorn eftersom rasterio saknades i testmiljön.

| Metod | Röda | Gula | Totalt | Tid |
| --- | ---: | ---: | ---: | ---: |
| Ursprunglig RGB | 110 | 31 | 141 | 7,95 s |
| Kompletterande RGB | 110 | 39 | 149 | 16,53 s |

Åtta extra förslag är inte verifierade kronor; vissa ligger nära bildkanten. Ingen oberoende referensräkning fanns.

## Kronkärnor (0.9.6)

Se [ursprungligt testprotokoll](rgb-cores-validation.md). Sammanhängande begränsade kärnor byggs kring kandidater med färg/textur. Närliggande överlappande förslag kan förenas med kompakt gemensam region och stark tvådimensionell anslutningssignal. Ytterligare förslag kräver separata kärnor och skiljesignal; blir gula. Överlappande kärnpixlar fördelas med skalrelaterat centrumavstånd. Konturer är partiella bildstrukturer, inte full kronyta, krontäckning eller stamläge. Vissa kandidater har bara punkter.

Samma ungefärliga yta (0,304 ha), avstånd 2,5 m, arbetsupplösning 10,01 cm/pixel, direkt matad metrisk skala.

| Policy | Röda | Gula | Totalt | Partiella konturer | Tid |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.9.5 | 110 | 39 | 149 | 0 | 16,83 s |
| 0.9.6 | 110 | 39 | 149 | 32 | 18,67 s |

Inga extra centrum eller borttagna dubbletter i den här ytan. Syntetiska tester gav ändrade kandidatantal för delade/separerade strukturer. Detta bevisar inte förbättring i verklig skog.

## Detaljgranskning (0.9.7)

Se [ursprungligt testprotokoll](rgb-review-validation.md). Andra granskningen av gula kandidater bearbetar ett begränsat originalbildsutsnitt åt gången, upp till 5 cm/pixel (ingen uppskalning, max 150 000 pixlar). Vid grövre än 15 cm/pixel eller för lite giltig omgivning förblir kandidaten gul. Kontrollerar kompakta färg- eller texturtoppar vid två fysiska radier, vegetation, radial kontrast, separationssignal och lokal sammanhängande region. Solbelysta kronor kan stödjas av absolut texturkontrast i två frekvensband. Tydligt slät icke-vegetation kan uteslutas; ogiltiga/otydliga bildområden förblir osäkra. Röda originalkandidater lämnas oförändrade; inga nya centrum skapas i detaljgranskningen. Källa i CSV: `rgb_review_appearance` eller `rgb_review_texture`.

Privat skogsyta ca 0,457 ha (återskapad från skärmbild, inte exakt sparad polygon), minsta avstånd 2,5 m; original ca 2 cm/pixel, grunddetektor 10 cm/pixel, detaljgranskning 5 cm/pixel.

| Policy | Röda | Gula | Totalt | Gul andel | Tid |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.9.6 | 126 | 49 | 175 | 28,0 % | 20,23 s |
| 0.9.7 | 133 | 42 | 175 | 24,0 % | 23,41 s |

49 granskade, sju övergick till rött, inga togs bort. Inga nya detektioner eller ändrade centrum. Målet 10–15 % gula är inte uppnått och får inte tvingas fram. Detta mäter klassförändring, inte precision/recall. Syntetiska tester omfattade ljusa/skuggiga texturkronor, gemensamma kärnor, släta skuggor, linjära rader, icke-vegetation, no-data, klippta bildutsnitt, grövre upplösning, begränsade originalutsnitt och sparning/öppning.

## Lokal lucksökning (0.9.8)

Se [ursprungligt testprotokoll](rgb-gap-validation.md). Ytterligare lucksökning använder två texturfrekvensband, skuggnormaliserad textur, vegetationsfärg, radial kontrast och fem fysiska kärnskalor 0,8–3 m. Skalan begränsas av närliggande kandidater. Överlevande förslag kontrolleras i originalutsnitt upp till 5 cm/pixel med befintliga fynd som konkurrenter. Alltid gula nya förslag, inga antalsmål, höjder, full kronyta eller ny modell. Högst 500 detaljkandidater med ytterligare arealberoende arbetsgräns.

Privat samma yta ca 0,421 ha, originalupplösning ca 2 cm/pixel, direkt angiven eftersom rasterio saknades.

| Policy | Röda | Gula | Totalt | Tid |
| --- | ---: | ---: | ---: | ---: |
| 0.9.7 | 150 | 55 | 205 | 32,4 s |
| 0.9.8 | 150 | 58 | 208 | 61,6 s |

Alla 205 tidigare kandidater bevarades; 64 kontrollerades och tre gula tillkom. En separat ungefärligt justerad Grok-bild angav 337 för hela ortobilden (inte jämförbar med den lilla ytan). 295 tydliga möjliga röda kryss extraherades med strikt mall, 155 inom ytan. Vid ett-till-ett-matchning inom 1,5 m matchade båda versionerna 103 med enbart rött och 124 med rött + gult; inga fler matchningar. Komprimering, överlapp, feljustering och detektionernas osäkerhet begränsar jämförelsen. Detta är inte facit, precision eller recall; Grok-markeringarna användes inte i detektorn. Ingen verifierad träffsäkerhetsvinst, därför är luckpasset valfritt.

Granska gula infördes för närbildskontroll, bekräfta/ta bort/lämna osäkert och visa/dölj grannar. Spara projektet för att behålla ändringarna. Manuella efterhandsändringar är inte oberoende referenser.

161 tester upptäcktes, 154 godkända, sju hoppades över på grund av saknade Qt/GIS-beroenden. Funktionstester av kompakta ljusa/mörka strukturer, dubbletter, avgränsning, släta/linjära mönster, kontroll av originaldata, sparad policy och begränsade utsnitt. Tiderna ovan avser utvecklingsmiljön, inte användarens Mac.

## Oberoende utvärdering

Använd exakt samma polygon och bild samt oberoende manuella centrum för synliga kronor. Referensen kontrollerar bildens fingeravtryck, dimensioner och polygon. Matcha en-till-en inom 1,5 m i projicerade metriska koordinater, med största möjliga antal matchningar. Precision = matchade/prediktioner; recall = matchade/referenser; F1 = 2 × matchade/(prediktioner + referenser). Odefinierade mått förblir odefinierade. Redovisa rött och rött + gult separat, utan bortsorterade tak. Annoteringsosäkerhet, skymda träd, positioneringsfel, tolerans och representativitet begränsar resultat. Detta är inte en generell felmarginal. Håll privata data borta från publiceringen.

Se även [lokal kronträning](local-learning.sv.md) och [markträning](terrain-learning.sv.md).
