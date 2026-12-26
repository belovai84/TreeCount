# Local terrain learning (0.10.1 experimental)

[English](terrain-learning.md) | [Svenska](terrain-learning.sv.md)

## How it works

The new **Terrain + crowns (local ML)** method applies a small trained terrain
classifier to existing candidate positions. It does not merely raise a global
tree-count threshold.

* Terrain classes: canopy, cropland, grass/open ground, buildings/roads, water.
  Training requires examples of both canopy and crops; the remaining classes
  are optional but strongly recommended for mixed environments.
* Features use physical ground scales: multiscale colour, luminance,
  texture bands, local variance, row/edge anisotropy and shadow evidence.
* A small one-hidden-layer neural network is trained locally with NumPy and
  SciPy. Model files are bounded checksummed JSON, no executable weights or
  external machine-learning libraries.
* A high non-canopy response at both the candidate centre and its nearby
  context can exclude red **and** yellow candidates. Conflicting evidence may
  change a red candidate to yellow. Weakly supported model areas are not
  automatically removed. The filter can still exclude real trees, especially
  isolated or shadowed crowns on terrain unlike the training images.
* The proposal stage defaults to the existing Detailed review RGB method.
  To use a truly learned crown-centre model as that stage, train a .tcmodel
  using exhaustively reviewed crowns (see [local crown learning](local-learning.md)),
  then select Project → Local training → Combine with trained crown model.
  The terrain classifier is not itself an individual-crown detector.
* Model responses are not calibrated probabilities. No tree heights, full
  crown boundaries or canopy cover are inferred. Output is a preliminary
  visible-crown inventory, not a stem count or land-cover survey.

## Train on your own orthophotos

1. Open a metric GeoTIFF, then draw a small homogeneous area of canopy, away
   from the image boundary if possible.
2. Project → Local training → Save terrain training plot, select the area
   class, and save a .tcland file. Repeat for distinct areas, including
   crop rows, grass, roofs/roads and water. Avoid mixed plots.
3. Choose Train local terrain model, select these files and save .tclmodel.
   At least two separate canopy plots and two separate crop plots are required.
   Use multiple sites, seasons, crown sizes, illumination and camera types.
4. Draw the inventory boundary and run Analysis → Crown analysis (RGB), with
   **Terrain + crowns (local ML)** selected in Advanced settings.
5. On later launches, use Select trained terrain model to load your model.
   To compare with the original method, change the RGB policy to Detailed
   review (0.9.7) and keep the same area and minimum crown spacing.

Private test distribution: a small preview terrain model may be supplied
inside the app. It is an initial model based on visual examples from a single
orthophoto, not a field-verified or independently validated model.
The GitHub source distribution contains no private model weights, training
samples, site coordinates, or photos. With no model present, the old
Detailed review policy remains available by default.

## Validation

Compare red and combined candidate sets against independently marked visible
crowns on photos from other flights. Model-derived or unreviewed Gemini/Grok
marks are not ground truth. Report omission and commission errors separately,
not just total counts. The program identifies exact training image files by
hash and warns against using them as independent accuracy tests. The same
site on another flight is also not a fully independent geographic test.

Synthetic regression tests check classifier learning, terrain filtering,
conservative local decisions, model integrity and saved project round-trip.
They are not real-world accuracy evidence.
