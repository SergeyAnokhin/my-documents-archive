# Duplicate Detection

Finds documents that are likely the same underlying paper (rescanned, re-uploaded
in a different file type, or re-OCR'd) by comparing two independent signals of
their **first page only**: a perceptual hash of the thumbnail image and, when
available, the existing text embedding. Scoring lives in
[`backend/app/services/duplicates.py`](../backend/app/services/duplicates.py);
the background job is the `find_duplicates` task type in
[`services/task_runners.py`](../backend/app/services/task_runners.py); results are
served by `GET /api/documents/duplicates` and shown in a fourth "Duplicates" view
on the home screen ([`HomePageDuplicatesResults.tsx`](../frontend/src/pages/home/HomePageDuplicatesResults.tsx)).

## Why first page only, and why two signals

Thumbnails are already first-page-only for PDFs (`pdf2image` renders page 1 —
see [`services/thumbnails.py`](../backend/app/services/thumbnails.py)), so no
extra rendering work is needed to satisfy that constraint.

| Signal | Source | Robust to |
|--------|--------|-----------|
| `image_score` | pHash of the thumbnail JPEG (`imagehash.phash`) | different scan resolution, JPEG re-compression, blur, a few degrees of scan skew |
| `text_score` | cosine similarity of the existing Chroma text embedding (`services/embeddings.py::get_vectors`) | different OCR engine noise between two recognitions of the same page |

`text_score` is only computed when both documents already have an embedding —
no OCR or embedding is triggered by this feature; it's a bonus signal on top
of whatever indexing has already produced.

## Scoring: max, not average

`combine_scores(image, text)` returns the **higher** of the two available
scores, not their average. This was changed after testing against a real
library: the same payslip re-saved as `.pdf` scored `image_score=97` (near-
identical thumbnail) but `text_score=38` — sentence embeddings capture topic
similarity, not near-duplicate text, so they are a much noisier signal here.
Averaging pulled the clearest true duplicate in the dataset below the noise
floor of unrelated documents; taking the max does not, since either signal
alone is strong enough evidence on its own.

## The noise floor, and why the threshold is 72

pHash of a scanned document is dominated by the mostly-white page background,
so unrelated documents routinely score 40-69% "similar" by image alone — this
is normal, not a bug. Measured against a real 9-document library, every
unrelated pair topped out at 68.8%, while the one genuine duplicate scored
96.9%, and simulated rescans (heavy JPEG re-compression, Gaussian blur, up to
5° of scan skew) stayed at 90-100%. `MIN_STORED_SCORE = 72.0`
(`services/duplicates.py`) sits in that gap with margin on both sides. Pairs
scoring below it are never written to the database — the table only ever
holds plausible candidates.

If your own library's noise floor turns out to sit closer to 72 (visually
near-identical form templates, for example), lower the constant and re-run a
force scan; there's no user-facing threshold control.

## Storage and incremental scanning

| Table/column | Holds |
|---|---|
| `documents.image_phash` | pHash hex string, computed once per document |
| `document_duplicates` | one row per scored pair ≥ threshold: `doc_id_a < doc_id_b`, `image_score`, `text_score`, `combined_score` |

The `find_duplicates` task (`services/task_runners.py::_find_duplicates`) is
incremental by default:

```
1. backfill_missing_hashes(db)   only documents with image_phash IS NULL
2. compute_new_pairs(db, new_ids) only pairs touching a newly-hashed document
```

Existing pairs are left untouched on a normal run — only documents added
since the last scan are hashed and compared against the whole library.
`config.force=True` wipes every `image_phash` and every `document_duplicates`
row first, then re-hashes and re-scores everything from scratch (use this if
you lower `MIN_STORED_SCORE` or otherwise change the scoring logic).

Pair generation is `O(new_docs × total_docs)` — deliberately simple, fine for
a personal-archive-scale library. There's no ANN/bucketing step for the image
side.

## API

`GET /api/documents/duplicates?min_score=72&limit=50&offset=0` — pairs sorted
by `combined_score` descending, each with both full `DocumentOut` payloads
(see [`docs/api.md`](api.md)). Reads only from the cache table; nothing is
computed on the fly.

Deleting a document (`DELETE /api/documents/{id}`) also deletes every
`document_duplicates` row that references it, so stale pairs never linger
after a hard-delete.

## Frontend: the Duplicates view

A fourth toggle next to List/Grid/Folders in `HomePageToolbar.tsx`
(`layoutMode: "flat" | "folders" | "duplicates"`). Independent of the regular
search/folder state — it fetches its own paginated list
(`listDuplicatePairs()` in [`api/documents.ts`](../frontend/src/api/documents.ts))
and renders `DuplicatePairCard` per pair, highest `combined_score` first. A
"Scan for Duplicates" button creates and runs a `find_duplicates` task
directly (works without Advanced Mode — this button does not go through the
Tasks panel) and polls until it stops running before refreshing the list.

### Quick delete: click to arm, Ctrl+click to delete

Per document in a pair, a delete button overlays the thumbnail
(`DuplicatePairCard.tsx`):

- A plain click does **not** delete — it swaps the icon for a text hint
  ("Ctrl+click to delete") for 3 seconds, then reverts.
- **Ctrl/Cmd+click deletes immediately**, armed or not — no confirmation
  dialog. This is intentional: the point of the view is clearing out a run of
  duplicates quickly, and requiring the arm step every time would defeat that.

Deleting hard-deletes the document (existing `DELETE /api/documents/{id}`
behavior — file, thumbnail, embedding, and row). The card removes every pair
referencing that document id from the local list immediately (a document can
appear in more than one pair) and dispatches `docintell:library-changed` so
the rest of the app (counts, embedded-ids, other open views) stays in sync.

## Testing

[`test_duplicates.py`](../backend/tests/test_duplicates.py) pins the scoring
formulas (`image_score`, `combine_scores` — including the max-not-average
regression), `backfill_missing_hashes` incremental/force behavior, and
`compute_new_pairs` threshold filtering, plus the `_find_duplicates` task
runner's incremental vs. force paths.
[`test_embeddings.py`](../backend/tests/test_embeddings.py) pins
`get_vectors()` against a real ChromaDB response shape — `"embeddings"` comes
back as a numpy array, and `x or []` on that raises `ValueError: The truth
value of an array... is ambiguous`, a real regression caught while building
this feature.
