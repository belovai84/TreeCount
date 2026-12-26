# Contributing to TreeCount (draft)

[English](CONTRIBUTING.md) | [Svenska](CONTRIBUTING.sv.md)

Work against the root Python modules. Tests use synthetic inputs or mocked inference; do not commit personal surveys, private locations, original flight imagery, credentials, or model weights. Generate a minimal reproducible synthetic case for bugs whenever possible.

Before proposing changes:

1. Run the tests on Python 3.12. Record OS, Python version, dependency versions, skipped tests and the specific feature tested.
2. Keep the offline RGB/CHM workflow independent of optional AI packages and cloud services.
3. Preserve Swedish and English controls, messages and user guides.
4. Do not claim an accuracy improvement based only on a changed count. Report one-to-one crown matches, false positives and missed visible crowns on consented reference annotations.
5. Document which files and model/data licenses apply. Do not add code or assets without permission.

See docs/packaging.md for release checks.
