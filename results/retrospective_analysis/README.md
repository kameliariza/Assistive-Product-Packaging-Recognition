# Retrospective product-disjoint analysis

This directory contains the executed reviewer analyses using deterministic seed
`42`, a 70/30 product-disjoint split, the frozen FAST/DEEP/V5/V6 per-image outputs,
and the local KB snapshot identified in `ANALYSIS_METADATA.json`.

## Scope and terminology

The split contains 244 development images and 105 retrospective-test images
(99 with an evaluable brand or product identity). No product grouping key appears
in both subsets. The manifest contains 301 grouping keys in total: 277 evaluable
product-identity groups plus 24 ineligible images assigned unique fallback keys.

All 349 images influenced historical rule or threshold development. Therefore,
these results are a **retrospective product-disjoint fixed-policy evaluation**,
not a genuinely untouched prospective held-out test.

## Main retrospective-test results

| System | Evaluated/spoken | Correct | Metric | Exact 95% CI |
|---|---:|---:|---:|---:|
| FAST | 99 | 34 | 34.34% accuracy | 25.09%–44.56% |
| DEEP | 99 | 52 | 52.53% accuracy | 42.24%–62.66% |
| BSP / SMART-GATED V5 | 9 | 8 | 88.89% spoken precision | 51.75%–99.72% |
| SSP / SMART-GATED V6 | 6 | 6 | 100.00% spoken precision | 54.07%–100.00% |

BSP coverage is 9.09%; SSP coverage is 6.06%. The SSP result means that no error
was observed among six spoken predictions. It does not establish population-level
100% safety.

For the complete 349-image dataset, SSP produced 20/20 correct spoken predictions.
Its two-sided exact 95% Clopper–Pearson interval is 83.16%–100.00%.

## Exact-KB seen versus unseen

The retrospective test contains 51 eligible images with an exact KB identifier
match and 48 classified as unseen exact SKU. No image falls exclusively into the
`seen_exact_label` category.

| Route | Seen exact ID | Unseen exact SKU |
|---|---:|---:|
| FAST accuracy | 50.98% (26/51) | 16.67% (8/48) |
| DEEP accuracy | 64.71% (33/51) | 39.58% (19/48) |

The gap indicates substantial benefit from exact KB coverage. It should be
reported alongside the aggregate result. Selective-policy unseen estimates are
too sparse for strong conclusions: both BSP and SSP spoke for only one unseen-SKU
image.

## Files

- `PRODUCT_DISJOINT_SPLIT_MANIFEST.csv`: per-image split and KB status.
- `PRODUCT_DISJOINT_SPLIT_BALANCE.csv`: view and quality distributions.
- `POLICY_SPLIT_SUMMARY.csv`: BSP/SSP results and exact intervals.
- `ROUTE_SPLIT_SUMMARY.csv`: FAST/DEEP results and exact intervals.
- `KB_LEAKAGE_TEST_SUMMARY.csv`: test-only seen/unseen results.
- `ANALYSIS_METADATA.json`: definitions, warnings, seed, and SHA-256 input hashes.
- `ANALYSIS_PAYLOAD.json`: structured source for the audit workbook.
- `JOURNAL1_RETROSPECTIVE_ANALYSIS.xlsx`: formatted audit workbook.

Regenerate the outputs from the repository root:

```bash
python tools/run_retrospective_analysis.py \
  --kb ../bpom_product_knowledge_flat_dedup.csv \
  --seed 42 \
  --output-dir results/retrospective_analysis
```
