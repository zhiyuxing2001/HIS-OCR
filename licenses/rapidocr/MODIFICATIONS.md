# RapidOCR-Derived Source Modifications

HIS-OCR includes a trimmed, local-only inference core derived from
`rapidocr==3.10.1` (RapidOCR, Apache License 2.0). The original license is in
`licenses/rapidocr/LICENSE`; model license and attribution details are in
`licenses/rapidocr/MODEL_LICENSES.md`. The application runtime does not import
the `rapidocr` package. RapidOCR remains a development-only dependency for
parity tests.

The application's local core lives under `his_ocr/ocr/rapidocr_core/` and was
modified for the following requirements:

- only bundled, local ONNX models may be loaded;
- only the ONNX Runtime `CPUExecutionProvider` may be used;
- no downloader, network model resolver, telemetry, CLI, visualization,
  optional inference backends, or external dictionary fallback is included;
- only the PP-OCRv6 small detection and recognition models used by this
  project are supported;
- text orientation classification, word-level boxes, and word-level
  alignment are omitted; the application works with upright report images
  and line-level confidence scores.

## Derivation by file

### `his_ocr/ocr/rapidocr_core/detection.py`

Path in RapidOCR: `rapidocr/ch_ppocr_det/utils.py` (detector utilities) and
`rapidocr/ch_ppocr_det/main.py` (detector wrapper and box sorting).

Modifications:

- removed the visualizer, downloader, and model resolver imports;
- removed the optional non-ONNX engine abstraction;
- retained the DB detection preprocessing and postprocessing algorithms and
  reading-order box sort;
- added the local `TextDetector` wrapper using the local CPU ONNX session;
- modernized type annotations and removed visualizer methods.

### `his_ocr/ocr/rapidocr_core/recognition.py`

RapidOCR paths: `rapidocr/ch_ppocr_rec/main.py` and
`rapidocr/ch_ppocr_rec/utils.py` (preprocessing and CTC decoding), following
the PaddleOCR recognition algorithm.

Modifications:

- implemented a local line recognizer that reads the character list from the
  recognition ONNX model's embedded `character` metadata;
- removed downloader, dictionary download fallback, model resolver,
  visualization, and optional engine handling;
- removed orientation classification and word-level output alignment;
- retained crop normalization, dynamic batch width, CTC greedy decoding, and
  line confidence calculation;
- added a check that the model output classes match the embedded character
  metadata.

### `his_ocr/ocr/rapidocr_core/image_ops.py`

RapidOCR path: `rapidocr/utils/process_img.py`,
function `get_rotate_crop_image`.

Modifications:

- retained the perspective crop and tall-crop rotation behavior;
- floored crop dimensions at one pixel to avoid degenerate crops;
- removed all other image mapping, padding, and resizing helpers because the
  current engine does not use those top-level image transformations.

### `his_ocr/ocr/rapidocr_core/onnx_session.py`

This is new application code, not a copy of RapidOCR code. It wraps
`onnxruntime.InferenceSession`, restricts providers to
`CPUExecutionProvider`, applies thread and memory options, and exposes model
metadata and single-input inference. It includes no download or fallback
paths.

## Models

The bundled `PP-OCRv6_det_small.onnx` and `PP-OCRv6_rec_small.onnx` files are
unmodified model artifacts sourced and pinned by `assets/manifest.ini`. Their
provenance and SHA-256 values are also recorded in
`licenses/rapidocr/MODEL_LICENSES.md`. During development the upstream
`rapidocr==3.10.1` package is used only to check that the local core produces
equivalent results on synthetic test images.

This file is a modification notice for the RapidOCR-derived source files. It
does not replace or modify the Apache License, Version 2.0.
