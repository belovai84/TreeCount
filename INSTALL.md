# Install TreeCount v0.10.3 on Mac

[English](INSTALL.md) | [Svenska](INSTALLERA.md) | [README](README.md)

## One-time setup without v0.3

1. Extract the separate Mac ZIP (not GitHub’s automatic source archive). Keep TreeCount.app and Installera TreeCount.command together.
2. Double-click **Installera TreeCount.command**. Terminal displays progress. On the first use you need internet and base Python 3.11, 3.12 or 3.13 (3.12 recommended). If you already have a base installation from Homebrew or python.org, you do not need to reinstall Python. Otherwise install from https://www.python.org/downloads/macos/ and run the command again.
3. When you see **KLART / READY**, open **TreeCount.app**.
4. Select Project → Open image or Open WebODM project, finish the boundary and choose Analysis → Crown analysis (RGB). RGB and CHM analysis work without internet after setup.

The environment is created under `~/Library/Application Support/TreeCount/runtime-v1-arm64` for Apple Silicon (or `runtime-v1-x86_64` for Intel). Dependencies are downloaded once. The app never searches older TreeCount folders. You can move the app. Keep old projects, original imagery and saved CHM or height models you still need.

## Menus

- **Project:** open image, WebODM or saved project, add CHM, save project, clear analysis, local training and reference counts.
- **Analysis:** run selected method, Crown analysis (RGB), Dense forest (AI).
- **Export:** PDF, annotated PNG, CSV and GeoJSON.
- **View:** crown outlines, yellow/blue markers, AI boxes, reverse scroll zoom.
- **Settings:** show/hide advanced analysis settings.
- Zoom, Fit view, Review yellow and area controls remain beside the map.

See the [complete analysis and settings guide](docs/analysis-settings.md) for all methods, manual options, initial values and examples.

## Troubleshooting

- Run the installer again if downloads were interrupted. Failed setup is not marked ready.
- If the application says its runtime is missing, run the installer first. Logs: `~/Library/Logs/TreeCount-setup.log` and `~/Library/Logs/TreeCount.log`.
- Core setup is lighter than optional DeepForest. Dense forest (AI) and other DeepForest-based methods need separate AI packages and may download weights on their first run. LAS/LAZ point-cloud import requires optional laspy/lazrs. See the [README](README.md) for source installation. RGB does not use DeepForest.
- To select another installed base Python in Terminal: `TREECOUNT_PYTHON="/absolute/path/to/python3.12" /bin/bash "/path/to/Installera TreeCount.command"` (replace paths). Do not use an old virtual environment.
- This is a test version, not a signed or notarized standalone Mac app. A future native PyInstaller bundle from GitHub is intended to include Python and dependencies and needs testing on clean target machines.

Optional add-ons (internet required during installation):

```bash
PY="$HOME/Library/Application Support/TreeCount/runtime-v1-$(uname -m)/bin/python"
"$PY" -m pip install 'laspy[lazrs]>=2.5,<3'
# Only for DeepForest-based analysis:
"$PY" -m pip install 'deepforest>=2,<3'
```

The embedded terrain model in the private tester is unchanged from 0.10.1. The source archive for GitHub includes only the approved cropped example (with a fictional coordinate grid), no original survey files or trained weights. Without a separate terrain model, it uses the previous RGB method; a new terrain model can be trained or opened under Project → Local training.
