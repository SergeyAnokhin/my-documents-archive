# Document Processing Map

Normal indexing is lazy: it reuses existing text, skips documents whose metadata
analysis is complete, and never changes classification. Before starting, the
Tasks panel shows route counts, estimated pages, and approximate provider cost.

## Where to change behavior

| Change | Start here | Also verify |
|---|---|---|
| Candidate selection, route counts, cost estimate | [`indexing_plan.py`](../backend/app/services/indexing_plan.py) | `test_indexing_plan.py`, `/api/tasks/index-plan` |
| Stage order, lazy execution, restart recovery | [`task_runners.py`](../backend/app/services/task_runners.py) | `task_runtime.py`, `test_tasks_recovery.py` |
| Mistral request/result handling | [`batch_ocr_mistral.py`](../backend/app/services/batch_ocr_mistral.py) | `batch_ocr.py`, `test_batch_ocr.py` |
| Gemini image/text routing | [`batch_ocr_gemini.py`](../backend/app/services/batch_ocr_gemini.py) | `ai_vision.py`, `test_batch_ocr.py` |
| Metadata or classification prompts | [`ai_analysis.py`](../backend/app/services/ai_analysis.py) | `ai_vision.py`, `batch_analysis.py` |
| Model eligibility and overrides | [`provider_capabilities.py`](../backend/app/services/provider_capabilities.py) | `ProviderSettingsPanel.tsx` |
| Indexing create/preview UI | [`CreateTaskModal.tsx`](../frontend/src/components/tasks/CreateTaskModal.tsx) | `api/documents.ts`, `taskConfig.ts`, i18n files |
| Immediate OCR Lab behavior | [`routers/lab.py`](../backend/app/routers/lab.py) | `services/lab.py`, `LabPage.tsx`, `lab-mode.md` |

## Indexing routes

| Route | Missing text | Existing text | Metadata | Classification |
|---|---|---|---|---|
| Mistral Batch + Gemini text | Mistral OCR Batch | Reused | Gemini text Batch | Unchanged |
| Local OCR + Gemini text | Native extraction/Tesseract/worker | Reused | Gemini text Batch | Unchanged |
| Gemini complete | Gemini vision Batch | Image omitted | Same Gemini Batch request | Unchanged |

TXT and DOCX are read locally. Existing PDF/image text is never replaced during
normal indexing. AI image requests include up to the first three PDF pages.
Embeddings are rebuilt locally after metadata is saved.

## Photos and HEIC

A photograph has no readable text: Mistral OCR returns only the placeholder
`[изображение]` and local OCR returns nothing. Analysing that as text would give
a useless "no text" summary, so the Mistral and local routes add a stage between
OCR and metadata analysis (`_describe_photos` in `task_runners.py`, pipeline stage
`gemini_photos`):

```
OCR stage ─► images with no readable text? ─► yes: clear OCR text, send image to Gemini vision
             (indexing_plan.is_blank_photo)         → visual description + summary + tags
                                              ─► Gemini text analysis (metadata only)
```

`is_blank_photo` is true for an image file whose OCR text, after removing image
placeholders and whitespace, has fewer than 3 characters. A raw Gemini JSON reply
that an earlier run saved as OCR text counts only by its `"text"` field, so those
photos are redone. The `gemini_complete` route clears such text first
(`_reset_blank_photos`) so the images go through vision. As elsewhere in indexing,
the document type is unchanged; run `reclassify_unclassified` afterwards to assign `photo`.

The metadata vision prompt (`VISION_METADATA_PROMPT`) asks the model to describe a
photo in `"text"`. If it still returns an empty `"text"`, the Gemini Batch saver uses
the summary as the OCR text (never the raw JSON) and completes analysis.

HEIC/HEIF files are opened through `pillow-heif`, registered once when
[`services/__init__.py`](../backend/app/services/__init__.py) is imported, so
thumbnails, OCR and vision all read them. Without that package they stay unreadable
(no thumbnail, OCR error). Browsers cannot display the original HEIC; only the JPEG
thumbnail is shown.

## File handling

| File | Free path | Visual path |
|---|---|---|
| TXT | Read file | Not applicable |
| DOCX | Extract paragraphs and tables | Not applicable |
| PDF with stored text | Reuse text | No image sent |
| Scanned PDF | Local OCR, Mistral Batch, or Gemini Batch | First 3 pages for AI requests |
| Image | Local OCR, Mistral Batch, or Gemini Batch | Single image |

## Classification

Classification is independent. `reclassify_unclassified` and `reclassify_all`
use Gemini Batch with a classification-only response and do not regenerate
metadata. Manual types are excluded. `recluster` remains taxonomy maintenance.

## OCR Lab and model capabilities

Lab calls are immediate, never Batch. Local OCR and Mistral return text only.
Vision analysis models return text plus metadata; text-only models can analyze
the newest OCR result or saved text. Normal Save does not overwrite classification.

Capabilities are inferred per model and manual overrides are stored under
`AIProvider.extra_params.capabilities`: `text`, `vision`, `ocr`, `analysis`, and
`batch`.
