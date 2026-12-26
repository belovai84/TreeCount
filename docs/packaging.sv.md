# Paketering och releasekontroll

[Svenska](packaging.sv.md) | [English](packaging.md) | [Startsida](../README.sv.md)

## Förhandsbygge, inte färdig installerare

Medföljande `.github/workflows/build-preview.yml` är ett manuellt startat experiment för respektive plattform. Skapar inte GitHub Releases. Testa lokalt på avsett operativsystem:

```sh
python -m pip install ".[build]"
python scripts/build_desktop.py
```

Granska `dist/`. Byggskriptet utesluter DeepForest och Torch. PyInstaller skapar mappaket med Python och beroenden, inte en installerare. Linux kan fortfarande bero på kompatibla systembibliotek. Mac-arkitekturen styrs av byggmiljön; separata arm64- och x86_64-byggen och tester krävs före påstående om stöd för båda.

TreeCount.app i Mac-testpaketet är annorlunda: engångsinstallationen skapar en egen grundmiljö i Application Support utan sökning i tidigare TreeCount-mappar. Kräver grund-Python och internet vid första installationen; inte fristående. Källkodspaketet har startmall men inga genererade Python-kopior. Kör `python scripts/sync_legacy_bundle.py` för att återskapa dem och synka krav med pyproject.toml. Vid framtida inkompatibla paketkrav, höj runtime-generation i runtime.sh och testa nyinstallation/uppgradering.

Förhandsbygget kör även den paketerade körbara filen utan synligt fönster på en syntetisk metrisk bild och kontrollerar slutförd RGB-analys. Verifierar grundläggande paketering i byggmiljön, inte Gatekeeper, Python-fri måldator, visuell kvalitet eller offlineinstallation på fysisk Mac.

## Före publik version

- Installera rena beroenden och kör relevanta tester på varje operativsystem, inklusive GeoTIFF-projektion och Qt-interaktion. Granska överhoppade tester.
- Bygg på målplattform, mät storlek, testa start och RGB/CHM med nätet avstängt och utan installerad Python. Testa CSV, GeoJSON, PDF.
- Verifiera DeepForest separat: hämtning/cache och inferens. Ingår inte i lättviktspaketet.
- Testa lokal träning (privata träningsfiler, spara/ladda modell och oberoende jämförelse) på målplattform och metrisk bild. Distribuera inte privata träningsfiler, modeller eller originalflygdata. Endast det godkända testutsnittet får distribueras enligt sitt separata tillstånd.
- Red ut licenser för tredje parts paket/modeller och licenstexter, inklusive binär distribution; TreeCounts källkod har MIT-licens; se LICENSE. Testdata har separat begränsat tillstånd.
- Granska macOS-signering/notarisering och Windows-distribution. Förhandsbyggen är inte signerade/notariserade eller installerartestade.
- Kontrollera alla publika filer, exempel och skärmbilder för behörighet och integritet. Använd syntetiska exempel om ägaren inte uttryckligen godkänt verkliga data.
- Tagga först efter godkännande. Behåll repo privat under granskning.

## Referenser

- [GitHub Actions Python-matris](https://docs.github.com/en/actions/tutorials/build-and-test-code/python)
- [PyInstaller plattformsspecifika paket](https://www.pyinstaller.org/en/stable/operating-mode.html)

## Hittills verifierat

Python-moduler och simulerade tester för egen installation/start har körts lokalt. Fristående byggen har **inte** körts och den lokala utvecklingsmiljön saknade PySide6/rasterio. Paketintervall beskriver avsedd kompatibilitet som den rena installationsmatrisen ännu måste bekräfta.

## Syntetiskt exempel

Kör `python scripts/make_demo.py data/demo` i installerad miljö för två syntetiska 600×400 GeoTIFF-bilder med sex kända placerade kroncentrum, utan privat flygfoto. Öppna ortobilden, avgränsa ytan över kronorna, kör RGB och testa CHM-läge med medföljande CHM. Funktionskontroll, inte bevis på verklig träffsäkerhet.
