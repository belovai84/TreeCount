# Lokal kronträning — experimentell 0.10.0

[Svenska](local-learning.sv.md) | [English](local-learning.md) | [Startsida](../README.sv.md)

## Vad modellen lär sig

En regulariserad logistisk regression med 17 egenskaper tränas på mänskligt märkta kroncentrum. Den använder lokal ljusstyrka, vegetationsfärg och texturkontrast i flera skalor, läser positiva exempel nära referenscentrum och negativa exempel tillräckligt långt bort. Den söker igenom arbetsrastret med marginal kring polygonen i stället för att utgå från äldre heuristiska kandidater. Lokala maxima filtreras med minsta fysiska avstånd och exakt inventeringspolygon. Underlag: detaljerad metrisk GeoTIFF, begränsad arbetsupplösning 15–25 cm/pixel. Ingen CHM, nätanslutning, GPU, extern AI-API eller extra paket behövs. Poängen är **inte en kalibrerad sannolikhet**. Rött har högre modellpoäng; gult lägre poäng över detektionsgränsen. Höjd och kronyta uppskattas inte. Dolda träd kan inte räknas tillförlitligt från RGB.

Detta är en enkel tränad basmodell, ännu inte en tränad neural detektor. Träffsäkerheten i verklig skog är inte fastställd. Inga förtränade vikter ingår. Lär av oberoende granskade kronor, inte av ett önskat totalantal.

## Datahantering och utvärdering

Träningsfiler (.tcdata) innehåller numeriska egenskaper, binära centrumetiketter, SHA-256 för källbilden och hash för provytan. Inga bildpixlar, sökvägar eller geografiska koordinater, men härledda data är fortfarande privata som standard. Vid träningsfiler från granskad inventering måste **alla** synliga kronor kontrolleras, inklusive missade kronor och falska markeringar. Ofullständig märkning ger otillförlitliga negativa exempel. Oberoende manuella .tcref-filer är föredragna för träning och utvärdering.

Modellen (.tcmodel) innehåller numeriska normaliserings- och regressionsparametrar, hashvärden för träningsbilder, metadata och kontrollsumma i begränsad JSON. Kontrollsumman upptäcker korruption, inte autenticitet. Sparade projekt med tränad analys innehåller även modellparametrarna. Publicera inte omedvetet privata data, modeller, referenser, bilder eller projekt. Tränaren kontrollerar filstruktur och dubblettytor, inte etikettens sanning. Använd separata, icke-överlappande ytor och bakgrund utan träd. Minst 20 märkta kronor är en funktionsgräns, inte rekommenderad datasetstorlek.

Avsätt hela oberoende flygningar/platser som testdata före träning. Byte-identiska bilder blockeras vid oberoende utvärdering, men skalade, beskurna eller omprocessade bilder kan kringgå kontrollen. Dela inte relaterade bilder mellan träning och test. Jämför gamla och tränade policyer på samma fullständigt märkta testytor, avstånd och ett-till-ett-tolerans 1,5 m. Redovisa precision, recall och F1 separat för röda respektive röda + gula. Dokumentera skogstyp, markupplösning, datatäckning, tid och modellversion; justera inte modellen efter slutligt test.

Gemini/Grok-resultat kan granskas visuellt som jämförelse och kan innehålla fel. Källkodspaketet importerar inte deras råa resultat till träningsetiketter och använder dem inte för träning. Vid framtida användning av tredje parts resultat, kontrollera villkor, tillstånd och distributionsrättigheter först. Använd egna oberoende mänskliga och tillåtna referenser.

## Kommandoradsträning

Efter installation:

```sh
python -m treecount_learning extract source.tif plot.tcref plot.tcdata
python -m treecount_learning train forest.tcmodel plot.tcdata other.tcdata
```

Referensen måste matcha exakt filidentitet och lagrad yta. Gränssnittet kör modellen på en ny yta och befintlig referensjämförelse redovisar ett-till-ett-mått. Använd mindre provyta vid minnes- eller upplösningsgränser. Inga extra körberoenden utöver NumPy, SciPy, Pillow och befintlig GeoTIFF-I/O.

## Hittills verifierat

Syntetiska enhetstester skapar olika slumpfröbaserade konstgjorda kronscener för träning och separat test. I det enkla syntetiska exemplet matchades samtliga 36 placerade centrum vid 1,5 m tolerans, utan extra detektioner. Testar träning, separat prediktion, avgränsning, separation och jämförelse — **inte** verklig skogsträffsäkerhet. Inga verkliga etiketter eller modeller distribueras i publikt paket. Qt- och GIS-tester behöver köras på målplattformar.

Före GitHub v1.0: samla oberoende annoterade flygningar, mät baslinje och tränad modell, verifiera plattformsbyggen, publicera reproducerbar dokumentation och godkänd kodlicens. Publicera endast källkod, syntetiska exempel och uttryckligen tillåtna träningsdata.
