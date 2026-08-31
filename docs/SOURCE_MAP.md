# FIXED26 source map

This folder is a cleaned rewrite of the local Qwen inference core. It avoids
publishing the duplicated GUI/batch scripts while preserving the relevant model,
prompt, payload, image, and routing settings.

| Rewritten component | Experimental source |
|---|---|
| Text model and Ollama endpoint | `app_scanner/scan_FIXED26_DEEP_batch_001.py`, lines 81-92 |
| Vision model and image settings | same file, lines 94-116 |
| Qwen2.5 text prompt | same file, lines 1775-1804 |
| Qwen2.5-VL visual prompt | same file, lines 1590-1628 |
| Ollama JSON payload | same file, lines 1471-1483 and 1630-1642 |
| Conservative VLM merge | same file, lines 1693-1755 |
| VLM fallback reasons | same file, lines 2889-2930 |
| FAST hard-disable behavior | `app_scanner/scan_FIXED26_FAST_batch_001.py`, lines 6928-6997 |
| Contour-based ROI extraction | `app_scanner/scan_FIXED26_DEEP_batch_001.py`, `auto_crop_object_lens()`, lines 797-880 |
| Packaging/category screening | `app_scanner/scan_FIXED26_DEEP_batch_001.py`, `category_for_object()` and `choose_prediction_after_lens()` router, lines 8300-8500 |

The experimental files for batches 001-004 contain the same prompts. Batch
differences are limited to input paths and generated metadata.

## Prompt fidelity

Ollama `/api/generate` receives one `prompt` field; there is no separate system
message in the reported implementation. The templates under
`src/fixed26/templates/` preserve the source text, including the encoding artifact
`NestlÃ©` in the visual prompt, because changing it would no longer be verbatim.

## Deliberate cleanup

- One reusable module replaces repeated full scanner scripts.
- Network errors and invalid JSON raise explicit exceptions.
- FAST never sends an image request.
- DEEP calls the VLM only when the conservative gate returns a reason.
- API keys, absolute local paths, raw images, model weights, and the complete
  proprietary/local knowledge base are excluded.

The included per-image CSV files retain experimental outputs but use portable
`images/<image_name>` references. `tools/sanitize_evaluation_paths.py` documents and
reproduces this path-only cleanup.
