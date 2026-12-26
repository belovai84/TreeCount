# Lokal markträning (0.10.1, experimentell)

[Svenska](terrain-learning.sv.md) | [English](terrain-learning.md) | [Startsida](../README.sv.md)

## Hur den fungerar

**Marktyp + kronor (lokal ML)** använder en liten tränad markklassificerare på befintliga kandidatpositioner, inte bara en höjd global antals- eller poängtröskel.

- Markklasser: trädkronor, åkermark, gräs/öppen mark, byggnader/vägar och vatten. Träning kräver exempel på både kronor och åker; övriga rekommenderas starkt i blandade miljöer.
- Egenskaper beräknas på fysiska skalor: färg, ljusstyrka, texturband, lokal varians, olika riktningar för rader/kanter och skuggindikatorer.
- Ett litet neuronnät med ett dolt lager tränas lokalt med NumPy/SciPy. Modellfiler är begränsad JSON med kontrollsumma, utan körbara vikter eller extra ML-bibliotek.
- Stark signal för annan mark än kronor både i centrum och närmiljö kan utesluta röda **och** gula kandidater. Motstridiga signaler kan göra rött gult. Svagt understödda områden tas inte automatiskt bort. Filtret kan ändå missa riktiga träd, särskilt isolerade eller skuggiga kronor på mark som skiljer sig från träningsbilderna.
- Förslag skapas normalt med Detaljgranskning. För att använda faktiskt tränad kroncentrummodell: träna .tcmodel med fullständigt granskade kronor (se [kronträning](local-learning.sv.md)), välj sedan Projekt → Lokal träning → Kombinera med tränad kronmodell. Markklassificeraren är inte själv en individkrondetektor.
- Modellpoäng är inte kalibrerade sannolikheter. Inga höjder, fullständiga kronpolygoner eller krontäckning uppskattas. Resultatet är en preliminär inventering av synliga kronor, inte stamräkning eller markkartering.

## Träna med egna ortofoton

1. Öppna metrisk GeoTIFF, avgränsa ren liten kronyta, gärna borta från bildkanten.
2. Projekt → Lokal träning → Spara träningsområde för marktyp, välj klass och spara .tcland. Upprepa för olika områden: grödrader, gräs, tak/vägar och vatten. Undvik blandade ytor.
3. Välj Träna lokal markmodell, välj filerna och spara .tclmodel. Minst två separata kronområden och två åkerområden krävs. Använd olika platser, årstider, kronstorlekar, belysning och kameror.
4. Avgränsa inventeringen och kör Analys → Kronanalys (bild) med **Marktyp + kronor (lokal ML)** vald under Inställningar.
5. Vid senare start, använd Välj tränad markmodell. För jämförelse med gamla metoden, välj Detaljgranskning (0.9.7) på samma polygon och kronavstånd.

Privat testdistribution kan innehålla en liten förhandsmodell från visuella exempel i ett ortofoto, inte en fältverifierad eller oberoende validerad modell. GitHub-källkodspaketet innehåller inga privata vikter, träningsdata, platskoordinater eller fotografier. Utan markmodell är Detaljgranskning förvald.

## Validering

Jämför röda och röda + gula mot oberoende märkta synliga kronor i andra flygningar. Modellskapade eller ogranskade Gemini/Grok-markeringar är inte facit. Redovisa missar och falska fynd separat, inte bara totalantal. Programmet identifierar exakt träningsfil via hash och varnar för användning som oberoende test. Samma plats i annan flygning är inte heller ett fullt oberoende geografiskt test.

Syntetiska regressionstester granskar träning, markfilter, försiktiga lokala beslut, modellers integritet samt sparning/öppning av projekt. De är inte bevis på verklig träffsäkerhet.
