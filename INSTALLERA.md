# Installera TreeCount v0.10.2 på Mac

[Svenska](INSTALLERA.md) | [English](INSTALL.md) | [Svensk startsida](README.sv.md)

## Engångsinstallation utan v0.3

1. Packa upp det separata Mac-paketet (inte GitHubs automatiska källkodsarkiv). Behåll TreeCount.app och Installera TreeCount.command i samma mapp.
2. Dubbelklicka på **Installera TreeCount.command**. Terminalen visar förloppet. Första gången måste datorn ha internetanslutning och Python 3.11, 3.12 eller 3.13. Python 3.12 rekommenderas; du behöver inte installera om Python om den redan finns som en grundinstallation från Homebrew eller python.org. Installera annars Python via https://www.python.org/downloads/macos/ och kör kommandot igen.
3. När det står **KLART / READY**, öppna **TreeCount.app**.
4. Välj Projekt → Öppna bild eller Öppna WebODM-projekt, avgränsa området och välj Analys → Kronanalys (bild). Du kan köra RGB-analys och CHM-analys utan internet efter installationen.

Miljön skapas under `~/Library/Application Support/TreeCount/runtime-v1-arm64` på Apple Silicon (eller `runtime-v1-x86_64` på Intel). Installationen hämtar grundpaketen en gång. Appen läser aldrig tidigare TreeCount-mappar. Du kan flytta appen. Ta inte bort gamla projekt, originalbilder, sparade CHM-filer eller höjdmodeller som du fortfarande behöver.

## Menyer

- **Projekt:** öppna bild, WebODM eller sparat projekt, lägg till CHM, spara projekt, rensa analys, lokal träning och referensräkning.
- **Analys:** kör aktuell metod, kronanalys från bild, tät skog (AI).
- **Export:** PDF-rapport, markerad PNG, CSV och GeoJSON.
- **Visa:** kronkonturer, gula/blå kryss, AI-rutor och omvänd scrollzoom.
- **Inställningar:** visa/dölj avancerade analysinställningar.
- Zoom, Anpassa vy, Granska gula och områdesverktygen finns kvar vid kartan.

Läs [analys- och inställningsguiden](docs/analysis-settings.sv.md) för alla metoder, manuella reglage, standardvärden och exempel.

## Om något inte fungerar

- Kör installationskommandot igen om hämtningen avbröts. En misslyckad installation märks inte som färdig.
- Om appen säger att installationsmiljön saknas: kör kommandot först. Loggarna finns i `~/Library/Logs/TreeCount-setup.log` och `~/Library/Logs/TreeCount.log`.
- Standardinstallationen är lättviktigare än den valfria DeepForest-installationen. Tät skog (AI) och annan DeepForest-baserad analys kräver separata AI-paket och kan behöva hämta modellvikter första gången. Import av LAS/LAZ-punktmoln kräver de valfria laspy/lazrs-paketen. Se README.md för alternativ installation från källkod. RGB-metoden kräver inte DeepForest.
- Behöver du välja en annan installerad grund-Python kan du i Terminal köra `TREECOUNT_PYTHON="/absolut/sökväg/till/python3.12" /bin/bash "/sökväg/till/Installera TreeCount.command"` (byt sökvägarna). Använd inte en gammal virtuell miljö.
- Detta är en testversion, inte en signerad eller notariserad fristående Mac-app. Ett framtida PyInstaller-bygge från GitHub ska även innehålla Python och de nödvändiga paketen; måste testas på rena målmaskiner.

Valfria tillägg för den som behöver dem (kräver internet under installationen):

```bash
PY="$HOME/Library/Application Support/TreeCount/runtime-v1-$(uname -m)/bin/python"
"$PY" -m pip install 'laspy[lazrs]>=2.5,<3'
# Bara om du vill köra DeepForest-baserad analys:
"$PY" -m pip install 'deepforest>=2,<3'
```

Den inbyggda markmodellen i den privata testversionen är oförändrad från 0.10.1. Källkodspaketet för GitHub innehåller endast det godkända testutsnittet (med fiktivt koordinatnät), inga originalbilder eller tränade modellvikter. Utan en separat markmodell använder det den tidigare RGB-metoden; en ny markmodell kan tränas eller öppnas i Projekt → Lokal träning.
