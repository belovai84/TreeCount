# Local learning — experimental 0.10.0

[English](local-learning.md) | [Svenska](local-learning.sv.md)

## What the first version actually learns

A 17-feature regularised logistic regression fits crown-centre evidence from
human annotated plots. It uses multi-scale local brightness, vegetation chroma
and texture contrasts, samples positives close to annotated centres and hard
negatives sufficiently far away, and scans the buffered working raster rather
than relying on the previous heuristic detector's candidates. Local maxima
are filtered by minimum physical separation and the exact inventory polygon.
Input is a detailed metric GeoTIFF, with bounded 15–25 cm/pixel working
resolution. No CHM, network, GPU, external AI API or additional package needed.
The classification score is **not a calibrated probability**. Red is a
higher model score, yellow a lower score above the detection threshold. No
height or crown area is inferred. No hidden or understorey stems can be
reliably counted from RGB alone.

This is a low-complexity baseline learned model, not yet a trained neural
detector, and accuracy has not been established on real-world forest.
No pretrained weights are shipped. Learn from independently checked crowns
rather than adjusting the expected number of trees.

## Data handling and evaluation

A training packet (.tcdata) contains numeric feature examples, binary centre
labels, a source-image SHA-256 hash and plot identity hash. It has no image
pixels, file paths or geographic coordinates, but it is still private derived
data by default. A reviewed inventory prompt requires examination of **all**
visible crowns, including missing crowns and all false marks. Partial
annotation makes the negative samples unreliable. Independently annotated
.tcref reference files remain the preferred training and evaluation inputs.

The model (.tcmodel) contains numeric normalisation and regression parameters,
training image hashes, metadata and a consistency checksum, in bounded JSON.
The checksum detects corruption, not authenticity. Saved learned analysis
projects also contain the model parameters. Never commit private datasets,
models, references, screenshots or project files by accident. The trainer
checks packet structure and duplicated plot identity, not annotation truth.
Use mutually disjoint plots and include non-tree background. 20 annotated
crowns is a minimum functional guard, not a recommended dataset size.

Hold out entire independent flights/sites before training. Byte-identical
images are blocked from independent evaluation, but resized, cropped or
reprocessed versions of the same imagery can bypass that check; never split
related images between train and test. Compare the old and learned policies
on the same fully annotated test plots and spacing, with one-to-one
matching tolerance 1.5 m. Report precision, recall and F1 separately for
red and red+yellow. Document forest types, GSD, data coverage, runtime and
model version. Do not tune on the final test set.

Gemini/Grok overlays can be inspected visually as comparative evidence and
may contain errors. This source package neither imports their raw output
as labels nor uses it in training. If future work uses third-party outputs,
check the relevant terms, permissions and distribution rights first. Training
on independently human-authored and permitted annotations is the supported
workflow.

## Command-line training

After installation:

    python -m treecount_learning extract source.tif plot.tcref plot.tcdata
    python -m treecount_learning train forest.tcmodel plot.tcdata other.tcdata

The original reference must match the exact file identity and stored area.
The GUI can run the trained model on a new plot; the existing reference
comparison reports one-to-one detection metrics. Use a smaller plot when
memory/resolution constraints are reached. The local model has no extra
runtime dependencies beyond NumPy, SciPy, Pillow and existing GeoTIFF I/O.

## Verification so far

Synthetic unit tests generate different seeded artificial crown scenes for
training and hold-out detection. The held-out 36 planted centres in this
simple synthetic scenario were all matched (1.5 m tolerance), with no
extra detections. This tests that the training, independent prediction,
scope, separation and evaluation path works; **not** forest accuracy.
No real labels or real models are distributed. Qt and geospatial tests
still need to run on supported desktop platforms.

Before GitHub v1.0, collect several independent annotated real flight data
sets, establish baseline and learned accuracy, verify cross-platform builds,
publish reproducible documentation and an approved code licence. Publish
only source, synthetic examples and explicitly permitted training assets.
