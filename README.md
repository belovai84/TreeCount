# TreeCount

[English](README.md) | [Svenska](README.sv.md)

**Local tree inventory from drone orthophotos.**

TreeCount is an experimental bilingual (English/Swedish) desktop application for finding visible tree crowns, reviewing detections and reporting an inventory. It is designed to work without QGIS, plugins, a cloud account or an API key.

**Version 0.10.3 — public beta candidate.** Tree counts are estimates, not ground-verified stem counts.

## Features

- Open an orthophoto or a WebODM project.
- Model-free RGB crown analysis inside a selected forest area on a metric GeoTIFF. Runs offline without downloading AI weights or installing PyTorch. Local search for shaded/blue-green foliage and texture peaks, plus bounded connected crown cores and a second check of nearby candidates. Detailed review of uncertain candidates uses native-image crops at up to 5 cm/pixel. Promotion requires multiple image cues and separation from competitors; remaining ambiguity stays yellow. Optional experimental gap search checks additional independent candidates using locally adapted crown scales and native-image detail. New gap candidates remain yellow. No additional packages beyond the core dependencies.
- Optional small trained terrain classifier (canopy, crop, grass/open ground, built surfaces and water); contextual filtering checks both red and yellow crown candidates. The trained crown-centre model can be used as its proposal stage. See [terrain learning](docs/terrain-learning.md).
- Optional experimental local trainable RGB crown-centre model, using fully reviewed annotations. No external model or new package; see [Local learning](#local-learning-v0100-experimental).
- Height-based crown segmentation with an optional canopy height model (CHM); optional CHM generation from appropriate DSM/DTM data or a point cloud.
- Optional local DeepForest inference in multiple scales and a focused dense-forest mode. The first model load may need Internet access.
- Draw an inventory boundary, zoom and pan, manually confirm, add or delete candidates. A review dialog shows each yellow candidate in a close-up with confirm, remove and skip actions.
- Save and reopen an analysis, or clear a project without restarting.
- Export a PDF report, annotated PNG, CSV candidate table and georeferenced GeoJSON map points.

## Quick start (Mac test ZIP)

1. Extract the complete ZIP (keep the app and the installation command together).
2. On the first use, double-click **Installera TreeCount.command**. It finds an installed base Python 3.11–3.13 (3.12 recommended) from Homebrew or python.org and installs the core dependencies in a dedicated per-architecture environment under `~/Library/Application Support/TreeCount/`. If necessary, install Python from [python.org](https://www.python.org/downloads/macos/) first.
3. When the installer says READY, open **TreeCount.app**. Once set up, RGB and CHM analysis run offline, and no older TreeCount folders are required. The installer skips downloads when its environment is already ready.
4. Open images and projects under **Project**, choose a method under **Analysis**, and export PDF, PNG, CSV or GeoJSON under **Export**. **View** contains overlay toggles and reverse scroll zoom; map controls remain visible. Use **Settings** for advanced detection settings.

See [INSTALL.md](INSTALL.md) for the English Mac setup guide or [INSTALLERA.md](INSTALLERA.md) for Swedish installation and troubleshooting. The test ZIP still requires a base Python and one Internet-connected setup; it is not a standalone or notarized macOS distribution. The separately prepared native PyInstaller builds are intended to bundle Python itself, and require native verification before release.

## Install from source

GitHub's automatic source archives do not include the generated application files in the Mac launcher. Use the separate Mac ZIP for double-click setup, or follow these source instructions.

Use Python 3.12 in a clean virtual environment (recommended). Source installation requires package downloads; RGB and CHM analysis do not need a connection after installation.

**macOS / Linux**

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
python treecount_v09.py
```

**Windows (PowerShell)**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe treecount_v09.py
```

To add optional DeepForest or point-cloud dependencies, install `".[ai]"` or `".[pointcloud]"` using the active environment's Python and pip. DeepForest is significantly heavier than the RGB-only engine and may download model weights. These extras are not included in the proposed lightweight native builds.

## Which analysis should I use?

| Analysis menu | When to use it |
| --- | --- |
| **Automatic analysis (current method)** | Normal starting point: runs the method currently selected. A newly opened metric orthophoto selects RGB; a WebODM project with CHM selects crown segmentation. Check the method shown before running. |
| **Crown analysis (RGB)** | Visible crown inventory using only a metric orthophoto, with no CHM or DeepForest required. Particularly useful with a suitable local terrain model in mixed surroundings. |
| **Dense forest (AI)** | Experimental multi-scale DeepForest comparison in a selected dense forest area where crowns touch. Requires optional AI packages and weights. |

Read the [analysis methods and complete settings guide](docs/analysis-settings.md) for all eight advanced methods, every manual setting, initial values, permitted ranges, effects of raising/lowering values, RGB policies and practical examples. [Svensk inställningsguide](docs/analysis-settings.sv.md).

See [test images and privacy](docs/examples.md) for a reproducible synthetic orthophoto + CHM example and the approved real RGB/CHM sample.

## Using only an orthophoto

1. Open a metric, projected GeoTIFF.
2. Select **Draw area**, click around the inventory area and finish the polygon.
3. Choose **Analysis → Crown analysis (RGB)**. It does not require the optional AI model.
   **Terrain + crowns (local ML)** is the default when a local preview terrain model is supplied. Otherwise **Detailed review (0.9.7)** remains the default; choose a trained terrain model under Project → Local training to enable contextual analysis. In Advanced settings, choose **Local gap search (experimental)** to try the optional 0.9.8 pass, or choose the 0.9.6 crown-core method, 0.9.5 additional search or original RGB method for controlled comparisons on exactly the same polygon and spacing. The extra pass did not establish an accuracy improvement in the private benchmark and costs extra processing time. A core outline shows only a connected image-feature region; some points have no outline. No canopy area, canopy cover or height is measured by this method. Opening a metric GeoTIFF selects the model-free RGB mode automatically.
4. Red crosses represent stronger candidate evidence, yellow weaker evidence, and blue excluded building candidates in applicable methods.
5. Inspect and correct detections; drag to pan, scroll or use +/− to zoom. Click **Review yellow** to inspect and resolve uncertain candidates one by one. Closing the dialog preserves edits made to the current analysis; save the project to keep them on disk.
6. Export a report or use **Export → Candidates (CSV)** / **Map points (GeoJSON)**.

For a new analysis with the same inputs, choose **Project → Clear analysis**. To select a different project, choose **New project / clear project**.

## Validate against independent manual marks

1. Open a metric orthophoto and draw a small forest plot, before running an automatic analysis. Alternatively, clear existing analysis results using **Project → Clear analysis**, which preserves the image and polygon; do not copy previous predicted centres.
2. Zoom in and independently mark the centre of every visible crown in the plot (click to add, right-click to remove). Avoid counting invisible or ambiguous understorey trees; ideally have another reviewer annotate the plot.
3. Choose **Project → Reference counts → Save manual reference count** to save a private small .tcref file.
4. Keep that exact polygon. Run Crown analysis (RGB), confirming replacement of the manual marks. Do not edit the result before evaluating.
5. Choose **Project → Reference counts → Compare with manual reference** and select the saved file. The dialog reports matches, unmatched predictions, missed marks, precision, recall and F1 for red and red+yellow separately. The matching tolerance is fixed at 1.5 m, with one-to-one maximum-cardinality matching. It is not a calibrated error margin.
6. Repeat with the older RGB policies on the same area, spacing and reference. Save the project if you want to restore the exact polygon later.

A reference is tied to the image fingerprint, dimensions and exact polygon. Never publish private references without permission. Results measure agreement with human visible-crown annotations on that plot, not invisible stems or general accuracy.

See [validation index](docs/validation.md), [gap search validation](docs/rgb-gap-validation.md), [detailed review validation](docs/rgb-review-validation.md) and [RGB core validation](docs/rgb-cores-validation.md) for what has actually been tested.

## Export and data interpretation

CSV includes every candidate in the current inventory area, including hidden yellow and blue markers. Classification is explicit: `tree`, `uncertain`, or `building`. IDs are assigned for each export; they are not permanent tree identifiers. Pixel coordinates correspond to the original displayed image. Longitude/latitude is included when the TIFF has usable affine georeferencing; otherwise these cells are empty. GeoJSON exports geographic **points** (not crown polygons) in WGS84 longitude/latitude and is refused for ungeoreferenced inputs. Heights, crown areas and model scores are empty/null when unavailable. Model scores are not calibrated probabilities. Crown centres do not represent surveyed trunk locations.

A metric GeoTIFF is required for area and physical-scale RGB detection. Without CHM, height and height thresholds are not available. The program does not infer a tree's height from a single RGB image. Visible crowns may be merged or split incorrectly. Understorey and occluded trees cannot reliably be counted. Building, crop and shadow confusion remains possible. Accuracy and error margins are not calibrated. Low data coverage suppresses area-based metrics; a review-only inventory does not imply zero trees.

Project files reference original rasters rather than embedding them. Keep these files in place. Original survey imagery, real coordinates and private model weights are excluded. The small approved test crop uses a fictional metric grid; GeoJSON from that sample does not identify a real location.

## License

Source code and documentation: [MIT](LICENSE). The approved [real sample](examples/forest-demo/README.md) has [separate permission](examples/forest-demo/LICENSE.txt) solely for use as TreeCount test data. Private model weights are not distributed.

## Development

```sh
python -m pip install .
python scripts/sync_legacy_bundle.py
python -m unittest discover -v
```

The Mac tester launcher contains generated copies of the root modules. Do not edit the embedded copies. The source-only archive excludes these copies; regenerate them with the script above. The [GitHub Actions test matrix](https://github.com/belovai84/TreeCount/actions/runs/51963042220) passed on macOS, Windows and Linux for the stability fixes preceding version 0.10.3. A manually triggered desktop preview-build workflow builds a native bundle and now smoke-tests the frozen executable with fictional metric imagery. The native preview-build workflow remains unverified. See [packaging notes](docs/packaging.md) before distributing builds, and [change history](CHANGELOG.md). See [contribution guidelines](CONTRIBUTING.md).

## Status and roadmap

- Collect independent manually annotated plots in several forest types; train the experimental local model and compare it with the existing RGB detector on separate flight data. No claim of improved accuracy yet.
- Continue validating separation of dense, touching and dark crowns using manual reference annotations; retain manual review.
- Test native, self-contained offline preview builds on actual Mac, Windows and Linux machines.
- Verify all dependency licenses and redistribution rights before distributing standalone binaries or model weights.
- Add an optional network-based detector only if wanted; the core workflow must remain offline.

The previous Swedish user guide and version history are retained in [docs/legacy-v0.9.3.md](docs/legacy-v0.9.3.md). 

## Local learning (v0.10.0 experimental)

TreeCount can train a small local crown-centre model from exhaustively reviewed
plots. This is a regularised multiscale RGB feature classifier, not a deep neural
network or a pretrained Gemini/Grok model. No extra dependencies or downloads.
Training and inference run locally; the existing v0.9.7 RGB policy stays available. A separately trained terrain classifier can be combined with the crown-centre model.

1. Open a detailed metric GeoTIFF and draw a plot. For an independent reference,
   clear previous analysis results, mark every visible crown and save a manual
   reference. Alternatively, correct a whole inventory: inspect all red/yellow
   candidates, remove false detections, and add every missed visible crown.
2. In **Project → Local training**, create training data from the saved manual
   reference or the exhaustively reviewed inventory. Save a private `.tcdata`
   packet. Use at least 20 annotated crowns to exercise training; much more
   diverse imagery is needed for real accuracy.
3. Choose **Train local crown model**, select the training packets and save the
   `.tcmodel` JSON file. The model contains learned numeric parameters, not
   the source photographs. No private models are included in the GitHub archive. The private test bundle may include a pilot terrain model trained only on visually labelled examples from one supplied orthophoto.
4. Open another orthophoto, draw an inventory plot, go to Advanced settings,
   select **Trained local model (experimental)** in the RGB policy menu and
   run Crown analysis (RGB). Select your model file when asked.
5. For independent evaluation, annotate a different image from another flight
   before viewing any predictions. **Project → Reference counts → Open reference boundary
   (without marks)** restores the exact plot. Run the new and old methods at
   the same spacing and compare each with the reference. The learned method
   blocks reference evaluation on byte-identical training images, even renamed.

See [local learning guide](docs/local-learning.md) for limitations, CLI use,
privacy and release criteria. Do not treat raw Gemini/Grok-generated overlays
as training truth or include their output in a public release without checking
permissions; use your own independently reviewed annotations.
