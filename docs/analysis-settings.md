# Analysis methods and settings — TreeCount 0.10.2

[English](analysis-settings.md) | [Svenska](analysis-settings.sv.md) | [README](../README.md)

## Which analysis should I use?

| Analysis menu | Best use | Requirements and limitations |
| --- | --- | --- |
| **Automatic analysis (current method)** (or **Analyse with current settings**) | Normal workflow: open the data, check the selected method and run it. Re-run after changing settings. | This is a run command, not a separate detection algorithm. Opening a metric orthophoto selects RGB; opening a WebODM project with CHM or adding a CHM selects crown segmentation. A non-metric image defaults to multi-scale AI. If you have already switched methods, the command runs the selected method. |
| **Crown analysis (RGB)** | Visible individual crowns in a metric drone orthophoto, including forest and mixed land where a trained terrain model is available. Recommended for lightweight offline inventory without CHM. | Draw and finish an inventory area first. Requires a projected metric GeoTIFF. Uses colour, texture and local crown features. A trained terrain classifier can suppress crop/road/other non-canopy detections. No height or complete canopy coverage is inferred; detection can be wrong. No DeepForest required. |
| **Dense forest (AI)** | Compare results in a selected dense stand where touching crowns make individual detection difficult. | Draw and finish an area first. Uses DeepForest image detection at multiple scales, consensus, duplicate suppression and extra gap search. Requires optional AI dependencies and model weights; first setup/load may require internet. This method does not use CHM, does not measure height, and is experimental. It is not necessarily more accurate than RGB or CHM. |

**Examples:** With only a metric orthophoto, start with Crown analysis (RGB). For mixed fields and forest, use Terrain + crowns (local ML) if you have a suitably trained terrain model; otherwise restrict the area to forest or trees to reduce false detections. With orthophoto + aligned CHM, use Crown segmentation and your inventory height profile. For dense canopy, compare RGB with Dense forest (AI), or CHM segmentation if height data is available. Use the same polygon for fair comparison.

The private tester distribution may contain an experimental terrain model trained on one image; the public source package deliberately does not include that model or private flight imagery. The default RGB policy without a model is Detailed review (0.9.7).

## Settings: choose a method

Open **Settings → Method** to see advanced methods. Then run **Analysis → Automatic analysis (current method)** / **Analyse with current settings**.

| Method | What it does | Data needed |
| --- | --- | --- |
| Crown segmentation | Detects peaks and segments crowns using canopy height, colour and shape. Can estimate heights and crown areas from suitable data. | Orthophoto + CHM (optional AI support) |
| AI (multi-scale) | Combines DeepForest predictions at multiple scales (target 5, 10, 15 cm/pixel when metric). Optional CHM adds height-based segmentation and fusion. | Image + optional CHM; AI add-on |
| Dense forest (AI) | Focused multi-scale AI (target 6, 10, 15 cm/pixel when metric) with consensus and gap search. | Image, selected polygon, AI add-on |
| Crown analysis (RGB, experimental) | Local colour/texture crown detection; choose an RGB policy below. | Metric GeoTIFF, selected polygon |
| AI + 3D | Fuses DeepForest detections with height peaks and roof evidence. | Orthophoto + CHM; AI add-on |
| Hybrid (fast) | Uses height peaks and RGB greenness, with optional roof filtering; simpler than full crown segmentation. | Orthophoto + CHM |
| 3D | Detects elevated peaks from CHM without a greenness requirement; elevated non-trees may be counted. | Orthophoto + CHM |
| AI (manual scale) | DeepForest on the image at a chosen scale and tile size; no CHM used. | Image; AI add-on |

CHM means canopy height model (height above ground, not elevation above sea level). A DSM alone is not a CHM. CHM-based results depend on alignment, ground model quality and valid coverage. Image-only methods cannot see hidden stems under other crowns or reliably measure height.

## Inventory profile and automatic settings

| Control | Explanation |
| --- | --- |
| Inventory: Young trees (2 m+), Mixed vegetation (5 m+), Mature trees (10 m+) | Sets the starting minimum height threshold for height-aware workflows. Choose based on the inventory objective, not simply the perceived age of the forest. The profile is disabled without a height-aware method; these are not species or age classifiers. |
| Adapt crown settings automatically (on by default) | Crown segmentation adapts settings around bounded defaults based on available height/colour structure, while keeping the profile's height threshold. Turn off to edit height, spacing, smoothing, green, peak merge, crown area limits and filter settings manually. Multi-scale AI with CHM uses its own automatic height presets. |

## Height and crown settings

Initial UI values are shown below; automatic adaptation or an opened project can change them. A greyed-out field is not editable because it is not relevant to the selected method or is automatically controlled.

| Setting | Initial value / allowed values | Meaning and effect |
| --- | --- | --- |
| Height (m) | 2; 0.5–80 m | Minimum height for eligible detections in applicable CHM methods. Raising suppresses short trees/vegetation; lowering includes smaller trees but may include non-trees. RGB-only/AI-only cannot apply this physical height limit. |
| Spacing (m) | 1.5; 0.5–10 m | Minimum separation of height peaks. Lower can separate close peaks but can split one crown; higher reduces duplicate peaks but can merge adjacent trees. Not the same as RGB crown spacing. |
| Smoothing (m) | 0.25; 0.25–2 m | Smooths the CHM before peak detection. Higher suppresses noise but can erase small or close crowns; lower preserves detail but can create false peaks. |
| Green (%) | 25; 0–100% | Vegetation colour requirement in Hybrid and Crown segmentation. Higher is stricter and may miss shaded or non-green crowns; lower allows weaker vegetation evidence. Not a fixed NDVI or species measurement. AI support can affect crown classification independently. |
| Merge shallow peaks (m) | 0.75; 0.1–3 m | Crown segmentation merges neighbouring segments when their height saddle is sufficiently shallow and other merge conditions pass. Higher merges more peaks; lower keeps more separate crowns but risks splitting a tree. This is a vertical saddle/relief threshold, not horizontal spacing. |
| Min. crown area (m²) | 2; 0.25–25 m² | Crown segmentation removes segments smaller than this limit. Raise to suppress tiny fragments, lower to retain small crowns at risk of noise. |
| Max. crown area (m²) | 150; 10–500 m² | Crown segmentation treats larger segments as uncertain and limits merging by this size. Raise to allow broad crowns; lower to flag oversized regions. It does not automatically split every large region into individual trees. Keep max ≥ min. |
| AI as support | Off | In Crown segmentation, optional DeepForest evidence can strengthen plausible crowns with weak colour evidence. Requires the AI add-on. Does not replace CHM or automatically detect every hidden/missed tree. |

## DeepForest settings

Available when an applicable AI method is active or AI support is enabled. AI runs locally after dependencies and weights are installed/cached. The score is not a calibrated probability.

| Setting | Initial value / allowed values | Meaning and effect |
| --- | --- | --- |
| AI threshold (%) | 25; 15–95% | Score threshold used in classifying detections; other cues and lower proposal floors also apply. Higher is stricter (can miss trees or leave them yellow); lower allows more weak candidates and false positives. |
| AI scale (cm/pixel) | 10; 5–40 cm/px | Target ground sampling of a georeferenced image for manual AI, AI + 3D or AI-supported crown segmentation. Smaller cm/px preserves more detail and costs resources; larger cm/px may miss small crowns but provides broader context per tile. Native resolution and memory limits govern actual scale; it is not extra detail. Multi-scale and Dense forest select scales automatically. |
| AI tile (px) | 600; 400, 600, 800 or 1000 px | Size of inference patches in pixels for manual-scale AI workflows. Larger tiles cover more context but use more memory; smaller tiles reduce context and may cut crowns at boundaries. Multi-scale and Dense forest use fixed internal tile strategies. |
| Min. crown width (m, AI box) | 2.5; 0.5–12 m | Only Dense forest (AI): minimum accepted AI box width criterion, which is not a physical crown measurement. Higher filters more small hypotheses and can miss small trees. Lower allows small crowns and fragments. On non-metric images, a relative criterion is used instead of metres. |

## RGB settings

| Setting | Initial value / allowed values | Meaning and effect |
| --- | --- | --- |
| Min. crown spacing (m) | 2.5; 1.5–5 m | Minimum separation between detected centres in RGB analyses. Lower may find more closely spaced crowns but may double-count; higher may suppress duplicate detections and also omit real neighbours. |
| RGB policy | Detailed review (0.9.7) without model; Terrain + crowns (local ML) if supplied | Selects the RGB detector or policy below. Does not change the required metric image or polygon. |

| RGB policy | Meaning / when to use |
| --- | --- |
| Detailed review (0.9.7) | Standard model-free offline method; checks weaker candidates using original-image detail and promotes only with additional evidence. |
| Local gap search (experimental) | Looks for extra supported centres in gaps; adds uncertain candidates only. Slower, no verified accuracy gain yet. |
| Crown cores (0.9.6) | Estimates partial connected crown-like image regions and checks nearby competing candidates; outlines are not full crown measurements. |
| Additional search (0.9.5) | Additional colour/texture proposals, especially darker foliage; extra hypotheses remain yellow. |
| Original RGB | Earlier model-free baseline for comparisons. |
| Trained local model (experimental) | Uses a user-trained crown-centre model (.tcmodel). Train from completely reviewed, independent human marks. |
| Terrain + crowns (local ML) | Uses a trained terrain model (.tclmodel) to contextualize RGB candidates. Optionally combines a trained crown-centre model. Useful for mixed terrain, but may incorrectly remove trees outside its training domain. |

See [terrain learning](terrain-learning.md) and [crown learning](local-learning.md) for model creation and validation.

## Roof filtering and view options

| Setting | Explanation |
| --- | --- |
| Building filter (on initially) | In applicable height-based methods, checks elevated smooth roof-like surfaces. Blue means excluded roof candidate; conflicting evidence may remain yellow. Not a general building detector or the RGB terrain model. |
| Filter strength (70%; 0–100%) | Higher relaxes the roof-shape acceptance criteria, so more elevated surfaces may be treated as roof-like; real crowns may be excluded. Lower is more conservative. Switch the filter off to disable it where applicable; zero strength is not necessarily off. |
| View → Show crown outlines (on initially) | Shows available boundaries; RGB partial cores are not full crowns. |
| View → Show yellow (on initially) | Shows uncertain candidates; hiding them does not delete or exclude them from exports. |
| View → Show blue (off initially) | Shows excluded roof candidates in applicable methods. |
| View → Show AI boxes (off initially) | Shows available AI rectangles; not precise crown polygons. |
| View → Reverse scroll zoom | Reverses scroll direction if mouse or trackpad feels inverted; does not change results. |
| Language button (SV/EN) | Switches Swedish/English; does not change analysis. |

## Practical tuning

1. Start with defaults. Draw a representative inventory area and save the exact boundary/project.
2. Run the suitable method. Review yellow and red marks; manually correct false detections and add missed visible crowns.
3. For small or dense crowns, test a smaller spacing (or AI box-width limit where relevant); for repeated marks on one crown, test a larger spacing or higher peak-merge threshold in the relevant method. Use small adjustments, not a target tree count.
4. Save the original corrected project before re-running. A new analysis replaces manual corrections after confirmation. Compare one parameter at a time with the same polygon and independent manual reference.
5. Higher counts, fewer yellow markers or agreement with another AI are not proof of improved accuracy. Red = stronger candidate evidence, not confirmed stem; yellow = needs review; blue = excluded roof candidate. No calibrated error margin is available. Missing heights, coverage or area metrics are reported as unavailable; do not treat them as zero.

[Back to English README](../README.md) | [Svensk inställningsguide](analysis-settings.sv.md)
