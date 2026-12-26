# Detailed review (0.9.7)

[English validation index](validation.md) | [Svensk valideringssammanställning](validation.sv.md)

The default desktop RGB policy now runs the same 0.9.6 visible-crown
detector followed by a second look at its yellow candidates. The previous
policies remain selectable in Advanced settings. Original red proposals
are untouched and no new centres are invented during this second pass.
A single bounded crop of the original raster is processed at a time,
targeting 5 cm/pixel or the actual coarser native resolution, without
upsampling. The crop is limited to 150,000 pixels. Above 15 cm/pixel,
or with insufficient valid surrounding image, the decision remains yellow.

The review looks for compact local appearance or texture domes at two
different physical radii, local foliage and texture, surrounding radial
contrast, and bounded connected regions near the proposal. Competing
centres must not share that region and need a broad separating valley.
Sunlit foliage can have lower relative texture than shadowed foliage,
so the appearance cue can instead be supported by positive absolute
texture contrast in two physical frequency bands. Clearly smooth,
non-vegetated candidates can be removed; invalid/ambiguous areas are not
treated as negatives. The thresholds are experimental heuristic rules,
not probabilities or a calibrated model. There is no percentage target
or assumed tree density. Stronger support does not prove a real tree.
No height, crown area or canopy cover is inferred; stored core outlines
remain partial image features. CSV records promotions via a source label
(`rgb_review_appearance` or `rgb_review_texture`).

## Private image check

Same approximate forest-strip polygon (0.457 ha, reconstructed from a
screenshot, not the user's exact saved polygon) across both versions;
2.5 m minimum spacing. Source TIFF contains a metric scale of about
2.00 cm/pixel; passed directly to the engine in this test because rasterio
is unavailable here. Original detector sampled at 10 cm/pixel, review at
5 cm/pixel. No private coordinates, raster or reference annotations are
included in the release archives.

| Policy | Stronger | Review | Total | Review share | Runtime |
|---|---:|---:|---:|---:|---:|
| v0.9.6 | 126 | 49 | 175 | 28.0% | 20.23 s |
| v0.9.7 | 133 | 42 | 175 | 24.0% | 23.41 s |

49 yellow candidates inspected, 7 promoted and 0 removed. No centre
positions or previously detected red candidates changed. The previous
v0.9.6 benchmark on a different 0.304 ha polygon is not directly
comparable. Timings are one measurement per method in the same test
environment, not a Mac performance guarantee. This comparison measures
classification changes, NOT detection accuracy. It does not show that
missed trees were recovered or the proposed 10–15% review-share goal
was reached. A smaller review share is desirable only when validated.

Synthetic tests exercise bright and shaded textured crowns, shared
cores, smooth shadows, linear rows, smooth non-vegetation, no-data,
clipped context, coarser resolution, bounded native crops and project
round-tripping with explicit promotion/rejection. Independently marked
visible crowns on the same image and polygon, using the existing .tcref
workflow, remain necessary for measuring precision, recall and F1.
