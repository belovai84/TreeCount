# Test images and privacy

[English](examples.md) | [Svenska](examples.sv.md)

## Available examples

The public source package includes a script to generate a fictional orthophoto and matching CHM; a small explicitly approved real example is also included. After installation, run:

```sh
python scripts/make_demo.py data/demo
```

Open the generated orthophoto, draw and finish a boundary containing the planted crowns and select Crown analysis (RGB). For a height-based comparison, add the accompanying CHM and run Automatic analysis with Crown segmentation selected. These fictional data test functionality, not real-world detection accuracy.

## Real-image test example

Open [examples/forest-demo](../examples/forest-demo/README.md) for a shared approximately 20 × 20 metre crop of RGB (2 cm/pixel) and CHM (25 cm/pixel). The CHM has 99.3% valid cells. Only this crop has been approved. Compare both methods on the same area. [Separate data permission](../examples/forest-demo/LICENSE.txt).

![RGB and CHM](../examples/forest-demo/preview.png)

### Guidelines for future real examples

With the image owner's approval, a small forest-only crop of a real orthophoto and matching CHM can be prepared for distribution. Do not publish the whole site, identifying landmarks, original file metadata (including EXIF/GPS, GeoTIFF location/tiepoints and coordinate references), private paths, sidecar files or training weights without permission. A metric sample for TreeCount should retain ground sampling and CHM heights above ground, but use an explicitly fictional projected grid with matching registration across both rasters. Never describe fictional coordinates or geographic exports as real locations. Remove unnecessary metadata and inspect exported files and their visual contents. Do not publish the original location or any mapping back to it. Removing coordinates reduces disclosure risk but does not guarantee that real imagery cannot be recognized.

Do not fabricate a CHM from an RGB image. Use the actual matching CHM (or clearly labelled synthetic test data). Real example files need owner review before inclusion. If precise counts are needed, use human-reviewed visible-crown reference annotations tied to the released example, not unverified AI counts.
