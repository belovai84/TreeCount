# Changelog

[English](CHANGELOG.md) | [Svenska](CHANGELOG.sv.md)

## 0.10.3 — stability beta

- Keep the map position stable when selecting or editing a tree changes the height of the details panel; the view no longer recentres underneath the pointer.
- Improve cross-platform GUI regression tests by waiting for viewport layout and measuring zoom anchoring in viewport pixels. Retain the checks that dragging never adds a tree and that a right-click removes the selected marker.
- Request UTF-8 explicitly when extracting PDF text in tests (Windows may use a different default encoding). The report generation itself is unchanged except for the version number.
- The stability fixes passed the GitHub Actions test matrix on macOS, Windows and Linux; six tests on Windows were skipped. Native standalone packaging and independent tree-detection accuracy remain unverified.
- No changes to the RGB, AI or CHM analysis algorithms, dependencies, file formats or offline workflow.

## 0.10.2 — menus and independent macOS setup

- Group opening, saving projects, reference counts and local training under Project; methods under Analysis; PDF, image, CSV and GeoJSON under Export; overlays and scroll direction under View. Keep review, region and zoom controls beside the map. Do not change the detection algorithm or default private pilot terrain model.
- The Mac test ZIP installs its own core Python environment once via Installera TreeCount.command. Launches never search older versions or depend on the v0.3 folder. The CHM dialog starts beside the current image rather than the old test directory.
- Installer dependency list is generated from pyproject.toml. Failed installations are not marked ready; retry is supported. First setup requires an installed base Python and Internet; the normal lightweight analysis needs neither downloads nor old application folders.
- Add isolated-launch/setup regression tests, bilingual menu/action-state tests, and an actual frozen-app synthetic RGB smoke check to the native preview builder. Native builds and GUI verification remain outstanding.

- Documentation: English and Swedish guides covering analysis menu choices, all advanced methods, manual options, setup, training and export. Documentation update only; no version or detection code change.

- Public beta candidate: MIT source, bilingual docs and a separately licensed, location-stripped RGB/CHM sample. Separate Mac setup and source archives; no pilot model weights.

## 0.10.1 — contextual terrain learning (experimental)

- New offline, small supervised terrain classifier, trained on user-labelled homogeneous plots. Uses multiscale colour, texture and orientation features plus a small neural network; no new package or online service.
- Terrain + crowns policy checks both likely and review candidates; strong non-canopy evidence can exclude a candidate, while ambiguous conflicts stay yellow. Retains earlier policies for comparison. Optionally combines with a separately trained local crown-centre model.
- Local project menu supports creating terrain sample files, training/loading a model, and combining a trained crown model. Saved projects embed the numeric model metadata for reproducibility.
- Private tester bundle may include a pilot model from one visually annotated orthophoto; source archive excludes private weights, imagery and annotations. This is not a general accuracy claim.
- Reports explain unavailable height, density and canopy-cover values on the first page without inventing measurements.

## 0.10.0 — local learned crown-centre prototype

- Add local training from exhaustive human-reviewed plots and independent manual references; private JSON training packets and a compact regularised multiscale RGB model. No new runtime dependencies, external API or pretrained weights.
- Add optional learned RGB detector scanning the selected image area, with physical duplicate suppression and clear uncalibrated classifications. Keep 0.9.7 default and all previous methods.
- Add local training menu, exact reference-boundary restore, model loading and model-aware report/session metadata. Block independent reference evaluation on byte-identical training images.
- Test on a synthetic separate image only; no verified real-world improvement yet. Document private data handling and GitHub release gates.
- New tests cover learned training, model corruption, exact reference-boundary and session round-trip, duplicate plots, and different-image synthetic detection. Local suite: 171 discovered, 164 passed, 7 skipped (missing Qt/raster GIS dependencies). A new Qt smoke test is included but was not run locally.

## 0.9.8 — experimental local gap search and guided yellow review

- Optional locally adapted image-only gap search examines compact texture and foliage features, then checks them against existing and competing candidates in higher-resolution native-image patches. New candidates remain yellow; existing candidates are preserved.
- Keep the 0.9.7 detailed-review policy as default: the real-image comparison did not establish improved accuracy and gap search takes longer. All five RGB policies remain selectable and are persisted.
- Add a guided close-up review of yellow candidates with confirm, remove, skip and overlay controls. No new runtime dependencies or model downloads.
- Private same-polygon comparison (approx. 0.421 ha): 150 red + 55 yellow → 150 red + 58 yellow; 3 new uncertain candidates, no additional matches against an approximate subset of Grok marks. See docs/rgb-gap-validation.md.
- Tests: 161 discovered, 154 passed, 7 skipped (missing Qt/raster GIS dependencies). Native macOS GUI remains to be tested.

## 0.9.7 — higher-resolution detailed review of yellow candidates

- Default desktop RGB policy performs the 0.9.6 analysis followed by a bounded original-image review at up to 5 cm/pixel. Checks foliage, multi-radius shape, local texture bands and separation from competitors.
- Promotes candidates only when additional image evidence agrees. Can exclude smooth non-vegetation; incomplete data remains uncertain. No forced reduction in yellow percentage, invented centres or changes to original red proposals.
- Keep older RGB methods for controlled comparisons; expose counts of reviewed, promoted and rejected candidates, the review sampling resolution, and the yellow percentage in desktop status and PDF. Promote-source labels are stored in projects and exports.
- No new dependencies or weight downloads. Original-image working patches are bounded to 150,000 pixels.
- Private same-polygon benchmark (approximate 0.457 ha): 126 red + 49 yellow → 133 red + 42 yellow, 175 total in both runs. Seven promotions, no exclusions; no independent ground truth. See docs/rgb-review-validation.md.
- Tests: 152 discovered, 145 passed, 7 skipped (missing Qt/raster GIS dependencies). Native macOS GUI remains to be tested.

## 0.9.6 — visible crown cores and independent reference evaluation

- Add bounded, marker-guided connected RGB crown-core regions, with local 2-D separation checks and a conservative overlap-based duplicate check. Preserve red classifications unless an overlapping shared core meets the duplicate conditions; additional proposals are yellow. Partial core outlines are experimental, not canopy measurements.
- Keep both older RGB policies selectable; default to the new policy in the desktop app. Prefer local RGB when opening a metric GeoTIFF without CHM.
- Add independent manual reference files and comparison of red versus red+yellow candidates using one-to-one matching within 1.5 m. No reference count is assumed.
- No new runtime dependencies; keep the existing three-million-pixel RGB working cap.
- Private same-polygon comparison: candidate totals unchanged (110 red, 39 yellow); 32 partial core outlines. Accuracy is unverified.
- Local tests: 145 discovered, 138 passed and 7 skipped (missing Qt/raster GIS dependencies). Native desktop and real raster georeferencing remain to be tested.

## 0.9.5 — complementary offline RGB crown search

- Preserve the original RGB baseline and optionally recover further hypotheses using log brightness, normalized foliage colour (including blue-green), relative fine-scale texture, compact response shape and centre-distance/saddle checks.
- All added hypotheses are yellow review candidates; no false precision in height, crown area or model score.
- Add an Advanced settings toggle, session policy persistence, recovery information in reports and CSV source labels.
- No new runtime dependencies or model downloads. The extra pass costs additional processing time.
- Local test suite: 134 discovered, 127 passed, 7 skipped (missing Qt/raster GIS dependencies). Native macOS GUI remains to be tested.
- Five synthetic regression tests cover shaded crowns, close textured centres, smooth shadows/stripes, single-crown preservation and polygon scope.
- Private orthophoto benchmark on the same approximate forest polygon: original 110 likely + 31 review; additional search 110 likely + 39 review. Counts are not field-verified; see docs/rgb-validation.md.

## 0.9.4 — GitHub preparation / pre-release

- Add CSV inventory export and WGS84 GeoJSON point export from the Project menu.
- Export all candidates within the current analysis scope, regardless of overlay visibility.
- Keep unknown measurements empty and reject geographic exports without a valid georeference.
- Add Python package metadata, optional dependency groups, English README, contribution notes, automated test and preview-build workflow templates.
- Correct version labels in the app, report and legacy launcher; add an actionable optional-AI error.
- Keep v0.9.3 RGB, dense forest, multi-scale and CHM detection logic unchanged.
- Local tests: 129 discovered, 122 passed, 7 skipped due to missing Qt/raster GIS dependencies. Actual native platform builds and the new UI/export flow still require validation.

## 0.9.3

- Experimental model-free RGB crown detector for a selected metric forest area.
- Adjustable crown-centre separation, multiscale colour and contrast analysis.
- Preserve prior optional DeepForest and CHM workflows.

## 0.9.2 and earlier

- Multi-scale AI, focused dense forest candidate search, project reset, zoom/pan fixes, manual review, CHM-based segmentation, reports and inventory polygons.
- See the archived user guide for detailed historical notes.
