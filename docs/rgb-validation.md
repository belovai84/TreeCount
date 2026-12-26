# RGB validation (0.9.5)

[English validation index](validation.md) | [Svensk valideringssammanställning](validation.sv.md)

The additional crown search is a conservative image-processing extension, not a trained classifier. It leaves original RGB classifications unchanged and adds only yellow review candidates. The original method is available by turning off Additional crown search in Advanced settings.

## What changed

- Log luminance and foliage chroma reduce sensitivity to uneven lighting.
- A separate response to local relative texture helps find some shaded blue-green crowns.
- Compact responses are considered at several physical scales.
- Candidate centres respect the configured minimum spacing; overlapping nearby hypotheses require a separation signal (a luminance or texture valley).
- Smooth shadow alone is not positive crown evidence. Some shadows, foliage fragments and reconstruction artefacts may still trigger proposals.

The work-size limit is unchanged at three million sampled pixels. Additional filtering takes extra time without installing any new packages. Counts, including red candidates, remain uncalibrated. The old algorithm's misses and false positives are not automatically corrected.

## Private comparison

Same approximate selected forest polygon (0.304 ha) on a user-supplied metric orthophoto; verified native ground scale supplied to the engine directly because rasterio is unavailable in this test environment. Spacing 2.5 m, working resolution 10.01 cm/pixel. RGB mode only. Orthophoto, polygon coordinates, and location are not included in the repository.

| Method | Stronger candidates | Review candidates | Total | Analysis time |
| --- | ---: | ---: | ---: | ---: |
| Original RGB | 110 | 31 | 141 | 7.95 s |
| Complementary RGB | 110 | 39 | 149 | 16.53 s |

The extra eight hypotheses need visual/manual validation; some are near the edge of usable imagery. This comparison does not establish accuracy, completeness or increased recall on real trees. No reference annotations or field count are available. Runtime is measured in the development environment, not on the user's Mac.

## Automated checks

The synthetic tests explicitly exercise two dark blue-green crown centres, two adjacent textured dark centres, smooth shadows and parallel row structure, a single broad crown and selection scope. The expected results concern generated image patterns, not field-validated trees.

## How to measure the next improvement

Use manually marked reference centres for **visible** crowns on several consented, high-resolution test plots. Fix the polygon, ground scale and a matching distance in advance; associate each reference and hypothesis at most once. Count matched crowns, missed references and unmatched detections separately for red and red+yellow. Report precision and recall and the reference annotation uncertainty; do not infer ground-level stem counts from inaccessible understorey. Keep private datasets out of the public repository.
