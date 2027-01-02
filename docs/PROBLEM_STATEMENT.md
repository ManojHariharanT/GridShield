# Problem statement

A utility may have many meters and limited inspection capacity. An unexpected reduction in demand might reflect vacancy, solar generation, a communication outage or meter interference. A simple fixed consumption limit ignores a household's previous pattern. A manual review of every daily series is expensive.

## Decision to support

Given the historical series available for each consumer, which accounts deserve a closer look? The target is a historical consumer label. The SGCC file supplies no verified event date, inspection narrative or loss quantity. A classifier trained on that file cannot locate a tampering event or calculate a charge.

## Objectives and evaluation

- Validate each row, preserve the original missingness and give operators a useful preview.
- Combine temporal and statistical features, compute a reproducible decision and explain its strongest influences.
- Keep screening, metadata quality, demonstration labels and human outcomes visibly separate.
- Measure precision, recall and the yield of a fixed inspection budget. Evaluate the burden of false alerts and the cost of missed cases with the utility.
- Provide a documented path to independent local validation with human oversight.

The key engineering constraint is consistency. Date order, clipping, scaling, model weights, tree range and threshold must match the trained bundle. The key operational constraint is uncertainty. Before field use, examine false alerts, assess local applicability and provide a correction process.
