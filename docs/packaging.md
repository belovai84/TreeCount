# Packaging and release checklist

[English](packaging.md) | [Svenska](packaging.sv.md)

## Preview build, not a released installer

The included `.github/workflows/build-preview.yml` is a manually triggered experiment for each native runner. It does not create GitHub Releases. To try it locally on the intended operating system:

```sh
python -m pip install ".[build]"
python scripts/build_desktop.py
```

Inspect the output in `dist/`. The builder excludes DeepForest and Torch. It uses PyInstaller directory bundles, which include Python and dependencies but are not an installer. Linux builds may still depend on compatible system libraries. macOS architecture depends on the selected runner/interpreter; a separate arm64 and x86_64 validation/build plan is required before claiming support for both.

The `TreeCount.app` in the Mac tester ZIP is different: its first-time setup creates an independent core runtime in Application Support, with no lookup of previous TreeCount folders. It requires a base Python installation and the network for setup. It is not a self-contained native build. The source archive includes the launcher template, but not its generated Python copies. Run `python scripts/sync_legacy_bundle.py` to recreate them and sync the installer requirements with pyproject.toml. When changing the core requirements in a future incompatible release, increment the runtime generation in runtime.sh and test a fresh install and upgrade.

The native preview builder now also launches the compiled executable in offscreen mode with fictional metric imagery and verifies an RGB analysis completes. This validates basic bundling on the build runner, not Gatekeeper, a Python-free target machine, visual UI quality or offline setup on an actual Mac.

## Before a public release

- Run clean dependency installation and all relevant tests on each OS, including GeoTIFF projection and Qt interaction; inspect test skips.
- Build on each target platform, measure bundle size, test launch and RGB/CHM analysis with networking disabled and no Python installation, then test CSV, GeoJSON and PDF export.
- Verify optional DeepForest's model download/caching and inference separately, not as part of the lightweight release.
- Test the local learning workflow (private training packets, model save/load and hold-out comparison) on native Qt and real metric imagery. Do not distribute private training packets, models or original survey data. Only the approved cropped test data may be distributed under its separate permission.
- Resolve and document third-party package and model licenses and notices, including binary redistributions; TreeCount source code is MIT-licensed; see LICENSE. The test data has separate limited-use permission.
- Review macOS signing/notarization and Windows distribution before distributing to other users. Preview artifacts are not signed/notarized or installer-tested.
- Check every public file, sample, and screenshot for permission and personal information. Use synthetic test data unless the owner explicitly approves a real dataset.
- Tag a release only after approval. Keep the initial repository private while reviewing.

## References

- GitHub Actions Python matrix guidance: https://docs.github.com/en/actions/tutorials/build-and-test-code/python
- PyInstaller platform-specific bundles: https://www.pyinstaller.org/en/stable/operating-mode.html

## Current verification

The Python module and simulated independent installer/launcher tests have run locally. Native builds have **not** been run, and the local environment lacks PySide6 and rasterio. The dependency ranges declare intended compatibility; the clean installation matrix has yet to confirm them.

## Fictional demo

Run `python scripts/make_demo.py data/demo` in the installed environment to generate two synthetic 600×400 GeoTIFFs with six known planted crown centres and no real survey imagery. Open the ortho, draw an area over the six crowns, and try the RGB analysis; also test CHM mode with the companion CHM. Use this for functional smoke testing, not as evidence of real-world accuracy.
