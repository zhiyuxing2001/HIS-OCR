# M3 quality evaluation

This document defines how M3 output quality is measured without committing or
uploading patient data. It is an internal development protocol, not a runtime
feature.

## Scope

M3 covers conservative text normalization, same-row reconstruction, section
heading formatting, laboratory-table hardening, table-line assistance, and
quality warning/guard behavior. It does not add medical interpretation,
inference, summarization, or reference-range output.

## Synthetic corpus

The test corpus lives in `tests/support/synthetic.py` and is generated from the
bundled font. It contains no patient data. M3 adds these manual samples to the
Windows test package:

| Sample | Purpose |
|---|---|
| `exam_report.png` | Headings on their own printed lines |
| `exam_report_inline.png` | Headings sharing a line with their content |
| `medical_record.png` | Record headings on their own lines |
| `medical_record_inline.png` | Inline colon-separated record headings |
| `lab_report.png` | Ruled laboratory table |
| `lab_report_grouped.png` | Printed group headings and compact results |
| `lab_report_two_column.png` | Side-by-side borderless tables with code and name columns |

Automated tests cover the same behaviors with controlled `OcrLine` fixtures,
synthetic images, and an end-to-end OCR path. They verify character
preservation, same-row joining, heading splitting, group headings, ignored
columns, wrapped item rows, multi-row headers through table geometry,
side-by-side borderless table blocks, code/name label columns, arrow flags, and
the automatic-copy warning guard.

## Approved de-identified samples

Real hospital documents may be used only after privacy approval:

1. Keep source images, expected outputs, and the approval record outside the
   repository, CI artifacts, and the application folder.
2. Use opaque IDs such as `sample-001`; do not put patient identifiers in file
   names, issue text, commit messages, or the evaluation worksheet.
3. Run the evaluation locally with the application or the `--ocr-file` path.
   Do not add network services, diagnostics upload, or result history.
4. Record only aggregate metrics and non-identifying layout notes in the
   worksheet. Do not save OCR text or screenshots with the worksheet.
5. Delete temporary evaluation outputs according to the hospital's privacy
   procedure.

The repository must remain safe to publish when these samples are absent.

## Metrics

Capture a pre-M3 baseline and the M3 result with the same sample set.

| Metric | Definition | M3 target |
|---|---|---|
| Silent row loss | Non-empty laboratory rows absent from the result without a warning | 0 |
| Compact lab coverage | Valid rows rendered as compact item/result lines in clear tables | At least 95% |
| Ambiguous-row safety | Incomplete, unknown-column, or uncertain rows retained raw with a warning | 100% |
| Non-whitespace preservation | Non-whitespace characters preserved in general/section modes, allowing whitespace-only normalization | 100% in tests |
| Inline heading handling | Configured inline headings split consistently without inventing new headings | 100% in tests and labeled samples |
| False heading insertion | Unconfigured text treated as a section heading | 0 |
| Formatting cleanup | Manual edits required to reach a paste-ready result: line joins, spaces, headings, table field cleanup; measured per sample by the reviewer | At least 30% fewer edits than the pre-M3 baseline |
| Warning guard | Auto-copy paused and the panel opened when warnings exist and the guard is enabled | 100% in tests |
| Offline/privacy | No network, new runtime dependency, registry write, or result/screenshot persistence | 0 exceptions |

If no approved de-identified sample set is available, run the synthetic tests,
record that fact, and mark the real-data rows of the evaluation as pending. Do
not claim hospital quality acceptance from synthetic tests alone.

## Acceptance record

Record this information outside the repository when real samples are used:

- Baseline and M3 revision identifiers.
- Number and document types of approved samples.
- Aggregate counts for each metric.
- Reviewer notes limited to layout findings, with no patient identifiers.
- Any Windows 10 display-scale or OCR edge cases found during manual smoke
  testing.
- Final decision: PASS / PARTIAL / PENDING.

The Windows 10 manual checks are tracked in
[`docs/windows-smoke.md`](windows-smoke.md).
