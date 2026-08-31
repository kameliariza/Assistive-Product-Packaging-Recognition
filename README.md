# Product Packaging Recognition - FIXED26 FAST/DEEP reproducibility package

Clean, GitHub-ready research package for the Qwen inference core and evaluation
artifacts used by the FIXED26 FAST and DEEP routes.

The original experimental scanner grew into several large, duplicated batch files.
This repository rewrites the relevant logic as a small Python package while
preserving the reported prompts and Ollama parameters.

## Included

- Rewritten Qwen2.5 text and Qwen2.5-VL visual inference core.
- FAST route: OCR text to `qwen2.5:3b`; image/VLM requests are never made.
- DEEP route: the same text stage followed by conservative
  `qwen2.5vl:3b` fallback when evidence is weak.
- Verbatim prompt templates and a source-to-line mapping.
- Five per-image evaluation CSVs and four summary tables.
- Offline unit tests; they do not require Ollama or model downloads.

This is the cleaned inference/reproducibility core, not the original desktop GUI.
PaddleOCR generation, the full BPOM knowledge base, raw images, and model weights
are intentionally excluded.

## Repository structure

```text
Journal1_GitHub/
├── configs/
│   └── fixed26.yaml
├── docs/
│   └── SOURCE_MAP.md
├── evaluation_per_image/
├── src/fixed26/
│   ├── templates/
│   ├── cli.py
│   ├── config.py
│   ├── ollama.py
│   ├── pipeline.py
│   └── prompts.py
├── tables_csv/
├── tests/
├── tools/
├── CITATION.cff
├── LICENSE
├── pyproject.toml
└── requirements.txt
```

## Installation

Python 3.10 or newer is recommended.

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
# source .venv/bin/activate

python -m pip install -e .
```

Install and start Ollama, then obtain the reported local models:

```bash
ollama pull qwen2.5:3b
ollama pull qwen2.5vl:3b
ollama serve
```

## Usage

FAST route:

```bash
fixed26 --config configs/fixed26.yaml --mode fast \
  --ocr-text "NESCAFE ICED CAPPUCCINO"
```

DEEP route with an image:

```bash
fixed26 --config configs/fixed26.yaml --mode deep \
  --ocr-text "NESTLE COFFEE" --image path/to/front_label.jpg
```

Batch input must contain `ocr_text` and may contain `image_path` and
`visual_hint`:

```bash
fixed26 --config configs/fixed26.yaml --mode deep \
  --input-csv input.csv --output runs/predictions.csv
```

## Prompt design

The full prompts are stored in:

- `src/fixed26/templates/qwen25_text.txt`
- `src/fixed26/templates/qwen25vl_visual.txt`

The implementation uses Ollama `/api/generate`, so there is no separate system
message. Dynamic OCR text is appended to the text template with the original
1,800-character limit. The visual template receives optional visual hints and OCR
text with the original 1,600-character limit.

See `docs/SOURCE_MAP.md` for provenance and the deliberate cleanup boundaries.

## Tests

```bash
python -m unittest discover -s tests -v
```

The tests verify prompt construction, FAST's no-VLM guarantee, DEEP fallback, image
payload creation, and conservative routing without contacting Ollama.

## Retrospective extended analyses

Run the product-disjoint split, exact-KB leakage audit, and exact binomial
confidence intervals with the frozen experiment outputs:

```bash
python tools/run_retrospective_analysis.py \
  --kb ../bpom_product_knowledge_flat_dedup.csv \
  --seed 42 \
  --output-dir results/retrospective_analysis
```

The command writes a deterministic split manifest, FAST/DEEP and BSP/SSP split
summaries, a seen-vs-unseen exact-SKU analysis, exact 95% Clopper–Pearson
intervals, input hashes, and an analysis metadata file.

Methodological warning: all 349 images influenced historical rule or threshold
development. The generated test subset is product-disjoint, but it is a
retrospective fixed-policy evaluation—not a genuinely untouched prospective test
set. A new external dataset is still required for the strongest held-out claim.

## Prospective untouched test set

The historical `raw_images` pool cannot be repurposed as a new untouched test:
all 1,807 image hashes already occur in the frozen split manifest. The repository
therefore includes a prospective collection protocol and a hash-gated builder:

```bash
python tools/build_untouched_test_set.py \
  --incoming ../new_capture_raw \
  --output-dir ../new_test_untouched_local \
  --historical-manifest ../dataset_splits/master_split.csv
```

See `docs/NEW_TEST_PROTOCOL.md` and `data/new_test_untouched/README.md`. The tool
copies only hash-novel images, anonymizes their filenames, and writes an auditable
manifest, annotation template, rejection log, and JSON audit summary.

## Evaluation artifacts

`evaluation_per_image/` contains:

- `MAIN_FAST_PADDLEOCR_QWEN25_FIXED25B_FIXED25B_BPV_EVAL.csv`
- `MAIN_DEEP_PADDLEOCR_QWEN25VL_FIXED25B_FIXED25B_BPV_EVAL.csv`
- `MAIN_QWEN25VL_SMART_GATED_V5.csv`
- `MAIN_QWEN25VL_SMART_GATED_V6.csv`
- `GLM_OCR_KB_DIRECT_BPV.csv`

For publication safety, absolute workstation paths in `image_path` are rewritten as
portable `images/<image_name>` references and internal `image_copy_path` values are
blank. The sanitization is reproducible with:

```bash
python tools/sanitize_evaluation_paths.py evaluation_per_image
```

This path-only cleanup does not modify predictions, OCR text, labels, timing values,
or evaluation metrics. Raw images are not distributed in this package.

`tables_csv/` contains:

- `MAIN_QWEN25VL_SMART_GATED_V5_SUMMARY.csv`
- `MAIN_QWEN25VL_SMART_GATED_V6_SUMMARY.csv`
- `VLM_ABLATION_TESTB349_SUMMARY.csv`
- `GLM_OCR_KB_DIRECT_BPV_SUMMARY.csv`

## Safety and limitations

This software is a research prototype for assistive product recognition. It is not
medical advice, regulatory verification, or a substitute for checking the physical
label. Results on the included test set do not guarantee deployment performance.

## Citation and license

Use `CITATION.cff` when citing this package. Code is distributed under the MIT
License. Dataset and image rights remain with their respective sources.
