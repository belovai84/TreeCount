# Experimental local gap search (v0.9.8)

[English validation index](validation.md) | [Svensk valideringssammanställning](validation.sv.md)

The desktop app keeps the v0.9.7 detailed review as the default. Select **Local gap search (experimental)** in Advanced settings to compare the new pass with the same image, polygon and spacing.

This pass searches gaps between existing candidates using two texture frequency bands, shade-normalized texture, foliage chroma and localized radial contrast. It considers five metric core scales from 0.8 to 3 m, constrained by nearby candidate scales, suppresses overlapping proposals and checks each surviving proposal on a bounded original-image patch at up to 5 cm/pixel. Existing candidates are competitors in that inspection. Additional supported proposals are always yellow, not confirmed detections. No count target, synthetic density fill, heights, full crown area or new model is introduced. Work is bounded to 500 review proposals, with an additional area-dependent workload guard.

## Private same-area benchmark

Original RGB orthophoto (converted to RGB as in the desktop app), an approximately 0.421 ha hand-selected forest plot, same polygon and inputs for both policies. Native resolution approximately 2 cm/pixel from projected TIFF metadata; because rasterio is unavailable in this execution environment, the benchmark provided that scale directly to the core analysis. Processing times on this environment, not the user's Mac:

| Policy | Red | Yellow | Total | Seconds |
|---|---:|---:|---:|---:|
| v0.9.7 detailed review | 150 | 55 | 205 | 32.4 |
| v0.9.8 experimental gap search | 150 | 58 | 208 | 61.6 |

All 205 earlier candidates were exactly preserved. The additional pass checked 64 proposals and added three yellow candidates. These are not verified tree crowns.

An externally generated Grok image states 337 trees across the entire orthophoto. That number is not comparable to the counts in this small selected plot. For a rough spatial check, the image was approximately aligned with the original and a strict four-arm red-cross template extracted 295 plausible clear marks; 155 fell inside the chosen plot. Overlapping marks, compression, imperfect alignment and subjective detections limit this comparison. With one-to-one matching within 1.5 m, both versions matched 103 of those marks using red candidates, and 124 using red plus yellow. There were no additional matches. This is not a ground-truth reference or a valid estimate of detection precision/recall. No Grok markings were used by the detector.

The new technique has not established improved accuracy on this image, and its additional time warrants keeping it optional. Tune and validate future methods against independent manual annotations on fixed plots with multiple forest types.

## Guided review

After an analysis, click **Review yellow** to inspect one candidate at a time in an original-image crop. A yellow ring identifies the candidate; neighbouring marks may be toggled. Confirm, remove, or leave it uncertain. Edits update the current analysis; save the project to persist them. Manual edits are not independent reference annotations.

## Tests and limits

161 tests discovered, 154 passed and seven skipped because Qt or raster GIS dependencies were unavailable. New tests include compact bright/dark features, suppression of duplicates and out-of-scope proposals, rejection of smooth/linear patterns, required native checks, session policy persistence, and bounded review crops. The desktop widget and macOS launcher still need testing on a real Mac. Private imagery and coordinates are not distributed.
