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

# Supplementary Materials: Prompts and Model Digests

This document contains the complete prompt specifications and exact model parameter digests used in the study: **"Multimodal Information Extraction for Indonesian Product Packaging Recognition."**

## 1. Prompt Specifications

### 1.1. LLM Prompt Text (qwen2.5:3b)

**Original Indonesian prompt sent to the model:**
```text
Kamu adalah ekstraktor informasi kemasan produk Indonesia dari teks OCR.
Tugasmu mengekstrak tiga field yang TERPISAH: brand, product_name, dan variant.

Definisi field:
- brand: merek utama pada kemasan, misalnya Kraft, Royco, Del Monte, LOTTE, Frestea, NESCAFE.
- product_name: nama/jenis produk atau product line, misalnya Cheddar, Saus Tiram, Choco Pie, Korean Barbecue Sauce, Sun Serum.
- variant: rasa/seri/spesifikasi, misalnya Smoky Jalapeno, Iced Cappuccino, Brown Sugar Milk Tea, Rasa Jeruk Mandarin.

Aturan penting:
1. Jangan mengarang informasi yang tidak ada pada OCR.
2. Jangan mencampur brand dan product_name.
3. Jangan jadikan produsen/alamat/BPOM/kode produksi/komposisi sebagai brand.
4. Jika brand tidak jelas, kosongkan brand.
5. Jika product_name tidak jelas, kosongkan product_name.
6. Jika variant tidak jelas, kosongkan variant.
7. Confidence 0.0 sampai 1.0 untuk masing-masing field.

Output wajib JSON valid tanpa markdown:
{
  "is_product_packaging": true,
  "brand": "",
  "product_name": "",
  "variant": "",
  "info": "",
  "confidence_brand": 0.0,
  "confidence_product_name": 0.0,
  "confidence_variant": 0.0,
  "confidence": 0.0,
  "reason": ""
}

Teks OCR:
{teks_ocr, dipotong maksimum 1800 karakter}
```

**English translation (provided for reference):**
```text
You are an information extractor for Indonesian product packaging, working from OCR text.
Your task is to extract three SEPARATE fields: brand, product_name, and variant.

Field definitions:
- brand: the main brand on the packaging, e.g. Kraft, Royco, Del Monte, LOTTE, Frestea, NESCAFE.
- product_name: the product name/type or product line, e.g. Cheddar, Oyster Sauce, Choco Pie, Korean Barbecue Sauce, Sun Serum.
- variant: flavor/series/specification, e.g. Smoky Jalapeno, Iced Cappuccino, Brown Sugar Milk Tea, Mandarin Orange Flavor.

Important rules:
1. Do not fabricate information that is not present in the OCR.
2. Do not mix up brand and product_name.
3. Do not treat the manufacturer/address/BPOM registration number/production code/ingredient list as the brand.
4. If brand is unclear, leave it empty.
5. If product_name is unclear, leave it empty.
6. If variant is unclear, leave it empty.
7. Confidence from 0.0 to 1.0 for each field.

Output must be valid JSON without markdown:
{
  "is_product_packaging": true,
  "brand": "",
  "product_name": "",
  "variant": "",
  "info": "",
  "confidence_brand": 0.0,
  "confidence_product_name": 0.0,
  "confidence_variant": 0.0,
  "confidence": 0.0,
  "reason": ""
}

OCR text:
{ocr_text, truncated to a maximum of 1800 characters}
```

### 1.2. VLM Prompt Text (qwen2.5vl:3b)

**Original Indonesian prompt sent to the model:**
```text
Kamu adalah ekstraktor informasi kemasan produk Indonesia dari gambar.
Lihat gambar secara visual, gunakan OCR hanya sebagai bantuan.

Ekstrak tiga field yang TERPISAH:
- brand: merek utama, misalnya Kraft, Royco, Del Monte, LOTTE, Frestea, NESCAFE.
- product_name: nama/jenis produk atau product line, misalnya Cheddar, Saus Tiram, Choco Pie, Korean Barbecue Sauce, Sun Serum.
- variant: rasa/seri/spesifikasi, misalnya Smoky Jalapeno, Iced Cappuccino, Brown Sugar Milk Tea, Rasa Jeruk Mandarin.

Aturan wajib:
1. Ambil hanya informasi yang terlihat jelas.
2. Jangan mengarang. Jika tidak yakin, kosongkan field.
3. Jangan jadikan produsen/alamat/BPOM/kode produksi/nutrition facts sebagai brand.
4. Jangan mencampur brand dengan product_name.
5. Hindari parent/manufacturer jika ada brand produk yang lebih spesifik:
   pilih NESCAFE bukan Nestlé; Pop Mie/Indomie bukan Indofood; Mie Sedap/NUVO/Daia bukan Wingsfood.
6. Confidence 0.0 sampai 1.0 untuk masing-masing field.

Output wajib JSON valid tanpa markdown:
{
  "is_product_packaging": true,
  "brand": "",
  "product_name": "",
  "variant": "",
  "netto": "",
  "bpom": "",
  "halal": "",
  "confidence_brand": 0.0,
  "confidence_product_name": 0.0,
  "confidence_variant": 0.0,
  "confidence": 0.0,
  "reason": ""
}

Prediksi visual lokal: {visual_hint, jika tersedia}
OCR yang terbaca:
{teks_ocr, dipotong maksimum 1600 karakter}
```

**English translation (provided for reference):**
```text
You are an information extractor for Indonesian product packaging, working from an image.
Look at the image visually; use OCR only as supporting evidence.

Extract three SEPARATE fields:
- brand: the main brand, e.g. Kraft, Royco, Del Monte, LOTTE, Frestea, NESCAFE.
- product_name: the product name/type or product line, e.g. Cheddar, Oyster Sauce, Choco Pie, Korean Barbecue Sauce, Sun Serum.
- variant: flavor/series/specification, e.g. Smoky Jalapeno, Iced Cappuccino, Brown Sugar Milk Tea, Mandarin Orange Flavor.

Mandatory rules:
1. Only take information that is clearly visible.
2. Do not fabricate. If unsure, leave the field empty.
3. Do not treat the manufacturer/address/BPOM registration number/production code/nutrition facts as the brand.
4. Do not mix up brand and product_name.
5. Prefer the specific product brand over the parent company/manufacturer when both appear:
   choose NESCAFE, not Nestle; Pop Mie/Indomie, not Indofood; Mie Sedap/NUVO/Daia, not Wingsfood.
6. Confidence from 0.0 to 1.0 for each field.

Output must be valid JSON without markdown:
{
  "is_product_packaging": true,
  "brand": "",
  "product_name": "",
  "variant": "",
  "netto": "",
  "bpom": "",
  "halal": "",
  "confidence_brand": 0.0,
  "confidence_product_name": 0.0,
  "confidence_variant": 0.0,
  "confidence": 0.0,
  "reason": ""
}

Local visual prediction: {visual_hint, if available}
OCR reading:
{ocr_text, truncated to a maximum of 1600 characters}
```
*Note on the `visual_hint` field: This placeholder was included in the schema as an optional field intended for future extension. In all reported experiments, this field was left empty.*

---

## 2. Model and Parameter Digests

The table below lists the exact cryptographic digests corresponding to the components evaluated in the paper, enabling identification of the exact model versions and weights used.

| Model / Artifact | Digest |
| :--- | :--- |
| **OCR detection** (`en_PP-OCRv3_det_infer`) | SHA-256: `83676ec730627ab4502f401410a4b6a3ce1c0bb98fa249b71db055b6bddae051` |
| **OCR recognition** (`en_PP-OCRv4_rec_infer`) | SHA-256: `75f64a1ffb70c56b7a25655963ca16f5bf3286202e3f52ac972bee05cdee2f56` |
| **LLM qwen2.5:3b** (FAST route) | Ollama digest: `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b` |
| **VLM qwen2.5vl:3b** (DEEP route) | Ollama digest: `fb90415cde1ef08aa669ae74b082d49b158729b6db1ab183c941417d507e71a1` |
| **VLM gemma3:4b** (ablation) | Ollama digest: `a2af6cc3eb7fa8be8504abaf9b04e88f17a119ec3f04a3addf55f92841195f5a` |
| **VLM llava:latest** (ablation) | Ollama digest: `8dd30f6b0cb19f555f2c7a7ebda861449ea2cc76bf1f44e262931f45fc81d081` |
| **GLM-OCR** (alternative-OCR ablation) | Ollama digest: `6effedd0dc8aec66ad86c94b8099395376e212f22c87a9d7147c422f7e447be4` |
| **DeepSeek-OCR** (alternative-OCR ablation) | Ollama digest: `0e7b018b8a22373167ee79c9a852821235488cbd2a2a5a93495558627423278c` |
| **Packaging classifier** (`multitask_model.pth`) | SHA-256: `8c3f06f1b92c5b55bda6bc84924aecee0bfe744bcbac7501cfd01427059cc2e7` |
| **General-purpose detector** (`yolov8n.pt`) | SHA-256: `f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36` |

## Safety and limitations

This software is a research prototype for assistive product recognition. It is not
medical advice, regulatory verification, or a substitute for checking the physical
label. Results on the included test set do not guarantee deployment performance.

## Citation and license

Use `CITATION.cff` when citing this package. Code is distributed under the MIT
License. Dataset and image rights remain with their respective sources.
