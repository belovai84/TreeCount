# RGB crown-core validation (0.9.6)

[English validation index](validation.md) | [Svensk valideringssammanställning](validation.sv.md)

The new method is experimental and does not infer a tree count from density.
It computes a connected local region from smoothed foliage appearance or
relative texture around candidate centres. A bounded, compact core may be
outlined on the map. A core is only a part of a crown-like feature, not the
whole crown, a canopy-cover estimate, or a stem location. Some hypotheses
cannot be given a credible outline and remain points. Unknown measurements
are empty. Crowns occluded by higher vegetation cannot be measured.

Nearby proposals can be merged if they share a compact region and both
appearance and texture support a high-signal connection in two dimensions.
A narrow shadow is not enough to force a split. Additional previously
suppressed proposals need a separate bounded core and a two-dimensional
separation signal; they remain yellow. Competition for core pixels is
resolved once using scale-relative centre distance. The configured minimum
centre spacing still applies. These are heuristic rules, not a trained or
calibrated classifier.

## Private comparison

Same approximate selected forest polygon (0.304 ha) and 2.5 m minimum
centre spacing as the private 0.9.5 test. Verified native ground resolution
was supplied directly to the engine because rasterio is unavailable in this
test environment. Working resolution 10.01 cm/pixel. No private raster,
coordinates, reference annotations or location are included in source packages.

| Policy | Stronger | Review | Total | Partial core outlines | Time |
|---|---:|---:|---:|---:|---:|
| 0.9.5 complementary RGB | 110 | 39 | 149 | 0 | 16.83 s |
| 0.9.6 core analysis | 110 | 39 | 149 | 32 | 18.67 s |

No extra centres or duplicate removals occurred in this plot. This is not
evidence that the real-tree count improved or that the 149 candidates are
149 trees. The synthetic tests exercise separate and shared crown-like
patterns where the reconciliation does change the candidate count. The new
validation workflow is the required next step for measuring accuracy.

## Independent manual marks

The user should annotate all visible crown centres on a small polygon
without automatic results on the screen. Save a .tcref file and retain
the exact same image and polygon across repeated methods. Reference file
validation checks the image fingerprint and dimensions and the polygon.
Use a saved analysis project to restore the polygon on a later day.

Compute agreement using one-to-one maximum-cardinality bipartite matches
within 1.5 metres in the projected image's metric coordinate system.
Precision = matched/predicted, recall = matched/reference, F1 =
2*matched/(predicted+reference). Undefined metrics remain undefined.
Report red and red+yellow separately; do not count excluded roofs.
Annotation ambiguity, occlusion, field-map error, matching tolerance and
sample representativeness limit interpretation. These results are not a
general error margin. An independently marked holdout area is needed to
check that heuristic improvements generalize beyond a development plot.
