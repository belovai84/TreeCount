# Validation notes — historical RGB development tests

[English](validation.md) | [Svenska](validation.sv.md) | [README](../README.md)

These are development comparisons, not independently established forest accuracy. Original reports contain the detailed methods, scope, runtime and limitations:

| Method | Stronger + review | Evidence |
| --- | --- | --- |
| 0.9.5 additional search | 110 + 31 → 110 + 39 | [RGB validation](rgb-validation.md) |
| 0.9.6 crown cores | 110 + 39 → 110 + 39 | [Core validation](rgb-cores-validation.md) |
| 0.9.7 detailed review | 126 + 49 → 133 + 42 | [Detailed review validation](rgb-review-validation.md) |
| 0.9.8 local gap search | 150 + 55 → 150 + 58 | [Gap search validation](rgb-gap-validation.md) |

Each row compares methods on the same approximate selected polygon; different rows may use different polygons. Counts and classifications are unverified. Read each report for exact conditions. Validate against independent human manual visible-crown marks, not the output of another AI. See [local crown learning](local-learning.md) and [terrain learning](terrain-learning.md).
