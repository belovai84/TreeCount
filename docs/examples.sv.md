# Testbilder och integritet

[Svenska](examples.sv.md) | [English](examples.md)

## Tillgängliga exempel

Det publika källkodspaketet innehåller ett skript för att skapa en fiktiv ortobild och matchande CHM; ett litet uttryckligen godkänt verkligt exempel ingår också. Kör efter installation:

```sh
python scripts/make_demo.py data/demo
```

Öppna skapad ortobild, avgränsa och slutför ytan över placerade kronor och välj Kronanalys (bild). För höjdbaserad jämförelse, lägg till medföljande CHM och kör Automatisk analys med Kronsegmentering vald. Fiktiva data testar funktionalitet, inte verklig träffsäkerhet.

## Verkligt testexempel

Öppna [examples/forest-demo](../examples/forest-demo/README.md) för ett gemensamt cirka 20 × 20 meter stort utsnitt av RGB (2 cm/pixel) och CHM (25 cm/pixel). CHM har 99,3 % giltiga celler. Endast detta utsnitt har godkänts. Ortofoto och CHM kan jämföras på samma yta. [Separat tillstånd för testdata](../examples/forest-demo/LICENSE.txt).

![RGB och CHM](../examples/forest-demo/preview.png)

### Riktlinjer för nya verkliga exempel

Med bildägarens godkännande kan ett litet skogsutsnitt av verklig ortobild och matchande CHM förberedas för distribution. Publicera inte hela området, igenkännbara landmärken, ursprunglig filmetadata (inklusive EXIF/GPS, GeoTIFF-position/referenspunkter och koordinatreferens), privata sökvägar, sidofiler eller tränade vikter utan tillstånd. Ett metriskt TreeCount-exempel bör behålla markupplösning och CHM-höjder över mark, men använda ett uttryckligen fiktivt projicerat koordinatnät som stämmer överens i båda rastren. Fiktiva koordinater eller geografiska exporter får inte beskrivas som verkliga platser. Ta bort onödig metadata och granska både filerna och bildinnehållet. Publicera inte ursprunglig plats eller uppgifter som kopplar tillbaka dit. Att rensa koordinater minskar risken men garanterar inte att verkliga bilder är oigenkännliga.

Hitta inte på en CHM från RGB-bilden. Använd den verkliga matchande CHM-filen (eller tydligt märkta syntetiska testdata). Verkliga exempel behöver granskas av ägaren före publicering. Vid behov av referensantal, använd egna manuellt granskade synliga kronor i den publicerade exempelfilen, inte obekräftade AI-antal.
