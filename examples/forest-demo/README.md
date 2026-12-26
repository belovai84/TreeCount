# TreeCount – verkliga testdata / real sample data

**Godkänt testexempel / Approved sample data.** [Separat datalicens / Separate data permission](LICENSE.txt).

## Svenska

Ett gemensamt skogsutsnitt på cirka 20 × 20 meter (0,04 ha) för TreeCount v0.10.3. Använd samma yta för att jämföra bildbaserad och höjdbaserad analys.

| Fil | Innehåll |
| --- | --- |
| `odm_orthophoto.tif` | Äkta RGB-ortofoto, 999 × 999 pixlar, cirka 2 cm/pixel. |
| `chm.tif` | Matchande höjdmodell över mark, 80 × 80 pixlar, 25 cm/pixel, Float32, meter. 99,3 % av cellerna har giltiga data. `-9999` är NoData. |
| `preview.png` | Visuell jämförelse av de två rastren. |

### Testa enbart bild
1. Öppna mappen `examples/forest-demo` i paketet.
2. Välj **Projekt → Öppna bild** och öppna ortofotot. Välj enbart bild om programmet frågar efter höjdmodell.
3. Avgränsa en yta i bilden och slutför den enligt instruktionen i programmet.
4. Välj **Analys → Kronanalys (bild)**. Granska gula kandidater och kontrollera att öppen mark inte räknas som träd. Höjder kan inte mätas från denna bild ensam.

### Testa med CHM
1. Behåll ortofotot och samma inventeringsyta.
2. Välj **Projekt → Lägg till CHM** och öppna den medföljande CHM-filen. Alternativt öppna hela mappen som WebODM-projekt.
3. Välj **Automatisk analys** (med höjdmodell); för att testa kronkonturer, välj metoden Kronsegmentering i inställningarna.
4. Jämför antal, kronkonturer, datatäckning och rapportens höjdnyckeltal. Enstaka celler saknar höjddata; originalets NoData har bevarats.

### Integritet och begränsningar
- Ursprunglig georeferering och filmetadata har inte kopierats. Båda filerna har samma nya, uttryckligen fiktiva metriska koordinatsystem (TreeCount fictional demo grid) och förskjutning. Det finns ingen koppling i geotaggarna till den verkliga platsen.
- Ursprunglig pixelstorlek, RGB-värden och CHM-höjdvärden i utsnittet har bevarats. Ingen höjd har konstruerats eller interpolerats i de levererade filerna.
- Koordinaterna i eventuella GeoJSON-exporter är inte verkliga geografiska positioner.
- Utsnittet saknar hus och tydliga större landmärken, men bildinnehåll kan ändå kännas igen. Bildägaren har godkänt just detta utsnitt som TreeCount-testdata. Använd inte materialet för andra ändamål.
- Detta är ett funktionstest, inte en kalibrering eller ett facit för antal träd. Träd som döljs av andra trädkronor kan inte säkert räknas från ortofotot.

## English

A shared forest crop of approximately 20 × 20 metres (0.04 ha) for TreeCount v0.10.3. Use the same area for comparing image-based and height-based analysis.

| File | Contents |
| --- | --- |
| `odm_orthophoto.tif` | Real RGB orthophoto, 999 × 999 pixels, approximately 2 cm/pixel. |
| `chm.tif` | Matching canopy height model above ground, 80 × 80 pixels, 25 cm/pixel, Float32, metres. 99.3% valid cells; `-9999` is NoData. |
| `preview.png` | Visual comparison of the two rasters. |

### Test image only
1. Open the `examples/forest-demo` folder in the package.
2. Choose **Project → Open image** and open the orthophoto. Choose image only when prompted for height data.
3. Define an inventory area and finish drawing it as indicated in the application.
4. Choose **Analysis → Crown analysis (RGB)**. Review yellow candidates and check that open ground is not counted as trees. Height cannot be measured from this image alone.

### Test with CHM
1. Keep the orthophoto and the same inventory area.
2. Choose **Project → Add CHM** and select the supplied CHM, or open the entire sample folder as a WebODM project.
3. Run **Automatic analysis** with height data; to test crown outlines, choose Crown segmentation in the settings.
4. Compare counts, crown outlines, data coverage and the report's height metrics. Some cells have no height data; original NoData is preserved.

### Privacy and limitations
- Original georeferencing and file metadata were not copied. Both rasters share a new, explicitly fictional projected metric grid and translation. No geotags link the files to the real location.
- Original pixel size, RGB values and CHM height values within the crop are preserved. No height values were synthesized or interpolated in the supplied files.
- Coordinates in any GeoJSON exports are not real geographical locations.
- The crop omits houses and major identifiable landmarks, but the visual content may still be recognizable. The owner approved this crop solely as TreeCount test data. Do not use the example for unrelated purposes.
- This is a functional example, not a calibrated or ground-truth tree count. Trees obscured by other crowns cannot be reliably counted from the orthophoto.
