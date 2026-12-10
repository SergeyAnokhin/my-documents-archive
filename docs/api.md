# API Reference — DocIntel Backend

Base URL: `http://localhost:8000`

## Documents

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/documents` | List documents. Params: `page`, `page_size`, `year`, `month`, `document_type`, `language`, `ocr_status` |
| GET | `/api/documents/tags` | Distinct tags across the whole library (sorted `string[]`) — powers the tag-input autocomplete |
| GET | `/api/documents/tree` | Full library folder structure (`FolderTreeNode`, recursive: `name`, `path`, `folders`, `documents`, `doc_count`, `total_count`) for the Explorer-style folder-browse view. `documents` uses the lighter `FolderTreeDoc` shape (omits `ocr_text`/`vision_description`) since every document in the library is returned in one response |
| GET | `/api/documents/duplicates` | Candidate duplicate pairs, `combined_score` descending. Params: `min_score` (default 72), `limit`, `offset`. Reads only from the `document_duplicates` cache table populated by the `find_duplicates` task — see [`docs/duplicates.md`](duplicates.md) |
| GET | `/api/documents/{id}` | Get single document |
| DELETE | `/api/documents/{id}` | **Hard-deletes** the document: removes the source file from disk, its thumbnail, its ChromaDB embedding, and the DB row |
| PATCH | `/api/documents/{id}/tags` | Replace tags (body: `string[]`) |
| PATCH | `/api/documents/{id}/date` | Set the document date (body: `{date}`). `date: null` re-infers it from the file path/ctime via `storage.infer_document_date()` |
| PATCH | `/api/documents/{id}/type` | Manually set document type (body: `{document_type: string}`). Sets `manually_classified=true` — batch jobs won't override it. |
| GET | `/api/documents/{id}/download` | Download original file (FileResponse). `?inline=1` serves it inline (used by the OCR Lab to embed PDFs/images) |

### Document response shape (`DocumentOut`)

```json
{
  "id": 1,
  "filename": "scan.pdf",
  "document_type": "passport",
  "classification_confidence": 0.92,
  "classification_source": "auto",
  "manually_classified": false,
  "tags": ["passport", "travel", "2024"],
  "summary": "Russian passport for Ivan Ivanov…",
  "language": "ru",
  "organization": null,
  "amount": null,
  "document_date": "2020-05-10T00:00:00",
  "ocr_status": "done",
  "vision_status": "skipped",
  "analysis_status": "done",
  "analysis_model": "gemini-2.5-flash (batch, metadata-only)",
  "api_cost_analysis": 0.00004,
  "...": "other fields omitted for brevity"
}
```

`document_type`: one of 30+ taxonomy slugs (e.g. `passport`, `birth_certificate`, `contract`, `invoice`, `diploma`) or `unclassified` when the LLM cannot confidently categorise the document. `"other"` is a legacy value treated equivalently to `unclassified` by batch jobs.

`classification_confidence`: 0.0–1.0 assigned by the LLM; null for manually set types.

`classification_source`: `"auto"` (LLM) or `"manual"` (user override).

`ocr_status` / `vision_status` / `analysis_status`: `"pending" | "done" | "skipped" | "error"`

## Upload

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/upload` | Upload file. Multipart `file` field. Returns `{document_id, filename, message}`. Triggers background OCR + AI Analysis. |

## Search

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/search` | Search documents. Params: `query`, `mode`, `year`, `month`, `document_type`, `tag`, `folder` (relative dir path), `language`, `ocr_status`, `quality` (advanced-mode gap filter: `no_ocr`/`no_embedding`/`no_analysis`/`no_summary`/`no_tags`/`single_char_tag`/`no_category`/`complete`), `page`, `page_size` |
| GET | `/api/search/embedded-ids` | Document ids that have a vector in ChromaDB: `{ids: number[]}` |
| GET | `/api/search/quality-counts` | Document counts per quality gap (for the quality-filter dropdown) |
| GET | `/api/search/ask` | AI Q&A over the archive. Params: `query`, `language`, `year`, `filter_language`, `depth` (1 fast / 2 normal / 3 deep — controls `n_retrieve`/`n_send`/`ocr_chars`), `debug` |

`mode`: `fulltext` (SQLite LIKE over `ocr_text + filename + summary`) · `semantic` (ChromaDB, Phase 4) · `hybrid` (Phase 4)

Response: `{items: SearchResult[], total, page, page_size, mode}` where `SearchResult = {document, score, highlight?}`

`quality=no_category` now means the category is truly missing (`document_type = null`) or still on the legacy `"other"` value. Documents already classified as `unclassified` are not included in this repair gap; `unclassified` is treated as a terminal auto-classification result. For the broader backlog count, use Admin stats `unclassified`.

**`/ask`** retrieves with hybrid (semantic top-K merged with fulltext keyword hits), sends the top `n_send` docs to the AI provider, and returns `AIAnswerResponse = {answer, sources, cost, model_name, docs_sent, depth, debug?}`. With `debug=true` the `debug` field (`AskDebug`) carries the full retrieval trace — `embedded_count` vs `total_docs`, the whole semantic ranking with cosine similarity and `sent`/`retrieved`/`dropped` flags, fulltext ids, the prompt sent to the LLM, and per-stage timings. Every request also logs an INFO `🔎 [ask] retrieval` table. `fallback_newest=true` means the candidate pool was empty (no embeddings / no keyword hits) and the answer was built from the newest documents.

## Admin

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/admin/stats` | `{total, indexed, analyzed, embedded, pending, errors, unclassified, api_cost_total, library_path}` — `unclassified` counts analysis-done docs with type `unclassified`/`other`/null; `library_path` is the resolved library folder (shown in the Admin panel) |
| POST | `/api/admin/sync` | Scan library for new files, queue OCR+analysis for each. **Hard-deletes** docs whose file is missing or sits inside `.docintell`. Returns `{found, new_files, removed, message}`. **Returns 503** (aborts before any delete) when the library disk is unreachable — guarded by `storage.check_library_accessible()` (`.docintell` sentinel), so an offline NAS never wipes the DB |
| POST | `/api/admin/batch-index` | Queue OCR+analysis for all pending docs. Param: `limit` (default 50) |
| POST | `/api/admin/reclassify-all` | Synchronous type-only classification from existing summaries. Param: `limit` (default 200). For large backlogs prefer the Gemini Batch task. |
| POST | `/api/admin/reclassify-unclassified` | Synchronous: re-run AI Analysis on `unclassified`/`other` docs where `manually_classified=false`. Param: `limit` (default 200). For large backlogs prefer the `reclassify_unclassified` task. |
| POST | `/api/admin/recluster` | Cluster-based recategorization: embed all analyzed docs → auto-select k → k-means → LLM names each cluster → apply new types. Background; no params. See [code-map.md](code-map.md) `recluster.py` entry. |
| GET | `/api/admin/folders` | List watched folders |
| POST | `/api/admin/folders` | Add folder `{path}`. Returns `WatchedFolderOut` |
| DELETE | `/api/admin/folders/{id}` | Remove folder |
| PATCH | `/api/admin/folders/{id}/toggle` | Enable/disable folder |
| GET | `/api/admin/providers` | List AI providers |
| POST | `/api/admin/providers` | Add provider `{name, provider_type, api_key, base_url?, model?}` |
| PATCH | `/api/admin/providers/{id}/toggle` | Enable/disable provider |
| PATCH | `/api/admin/providers/{id}/order` | Set `sort_order` (body: `{sort_order}`) — provider priority within its section |
| PATCH | `/api/admin/providers/{id}/model` | Switch the model (body: `{model}`). Also regenerates `name` as `provider_type/model`, preserving any trailing `[key_label]` |
| PATCH | `/api/admin/providers/{id}/settings` | **Replaces** `extra_params` wholesale (body: arbitrary dict, e.g. `image_policy`, `temperature`, `capabilities`). Null/empty values are stripped |
| POST | `/api/admin/providers/{id}/models` | List models available to an existing provider, using its stored API key |
| POST | `/api/admin/providers/models` | List models for credentials not yet saved. Body: `{provider_type, api_key, base_url?}` — powers the add-provider form |
| DELETE | `/api/admin/providers/{id}` | Remove provider |
| GET | `/api/admin/arena-ratings` | Cached LM Arena star ratings `{model_id: {text, vision}}` (0–5), shown in the model picker |
| POST | `/api/admin/arena-ratings/refresh` | Re-fetch the LM Arena leaderboard and update the cache. Returns `{updated, ratings}` |
| GET | `/api/admin/providers/export` | Full provider config incl. **API keys**: `{version, providers:[…]}` (backup/migrate) |
| POST | `/api/admin/providers/import` | Restore providers. Body: `{providers, replace}` — `replace:true` wipes existing first, else appends |
| GET | `/api/admin/usage` | Recent usage-ledger rows. Params: `usage_type?`, `provider_type?`, `since?`, `until?`, `limit` (default 200). See [ai-usage.md](ai-usage.md) |
| GET | `/api/admin/usage/summary` | Totals + breakdowns by type/provider/model/day (super-user usage screen) |
| GET | `/api/admin/usage/pivot` | 2-D pivot. Params: `row`, `col`, `metric` (`count\|cost\|tokens_in\|tokens_out\|tokens`), `since?`, `until?` |
| DELETE | `/api/admin/usage` | Clear the usage ledger |
| GET | `/api/admin/settings` | Get all app settings `{key: value}` |
| PATCH | `/api/admin/settings` | Upsert settings. Body: `{key: value, ...}`. Key: `enable_ai_vision` (`"true"`/`"false"`) |
| GET | `/api/admin/type-icons` | Custom type → Lucide icon name map (`custom_type_icons`), consumed by `typeIcons.ts::setCustomTypeIcons` |
| GET | `/api/admin/type-names` | Custom type multilingual labels `{slug: {en, fr, ru}}` (`custom_type_names`, written by recluster). `{}` when unset |
| POST | `/api/admin/update-type-icons` | Ask the LLM for icons for every library type lacking one. Returns `{updated, icons}`. See `services/type_icon_suggestion.py` |
| GET | `/api/admin/log` | Recent log entries. Param: `limit` (default 100). Each entry has a `level` (`trace|debug|info|warning|error`); the Log tab filters client-side by minimum severity |
| GET | `/api/admin/backups` | List DB backup snapshots `[{name, size, modified}]`, newest first. Surfaced in the advanced-mode Backup tab |
| POST | `/api/admin/backups` | Create a snapshot now (same rotation as the sidecar). Returns `{created}` |
| GET | `/api/admin/backups/download` | Download a snapshot as a file (`docintell-<mtime>.db`). Param: `name`; 400 on unknown/invalid name |
| POST | `/api/admin/backups/upload` | Multipart `file` (a SQLite DB). Validated (SQLite header, `integrity_check`, has a `documents` table; 400 otherwise) and **added to the list** as `docintell.db.backup.uploaded-<UTC timestamp>` — **not restored**. Never rotated/pruned (non-numeric suffix). Returns `{created}` |
| DELETE | `/api/admin/backups` | Delete an **uploaded** backup. Param: `name`; 400 for numbered snapshots (rotation-managed), unknown or invalid names. Returns `{deleted}` |
| POST | `/api/admin/backups/restore` | Restore the DB from a snapshot. Body: `{name}`. Replaces the live DB (saves a `docintell.db.pre-restore` copy first); 400 on unknown/invalid name |
| GET | `/api/admin/backups/keep` | Current retention count: `{keep, min, max}` (`AppSettings` row `backup_keep`, falling back to the `BACKUP_KEEP` env var) |
| PATCH | `/api/admin/backups/keep` | Set how many newest snapshots to retain. Body: `{keep}`; 400 if outside `[min, max]` (1–30). Applies to both the sidecar and manual creation; snapshots past the new count are pruned on the next backup |

`provider_type`: `"openai" | "gemini" | "deepseek" | "openrouter" | "mistral"`

Default models per provider: OpenAI → `gpt-4o-mini`, Gemini → `gemini-2.5-flash`, DeepSeek → `deepseek-chat`, OpenRouter → `openai/gpt-4o-mini`, Mistral → `mistral-ocr-latest`

`supports_batch` is `true` for `gemini` and `mistral` — they offer a batch API at ~50% discount. Provider objects include this field so the UI can filter to batch-capable providers when creating batch tasks.

Provider responses also include `capabilities = {text, vision, ocr, analysis, batch}`.
Values are inferred per model and can be overridden through provider settings
under `extra_params.capabilities`.

`mistral` is vision-only (dedicated OCR endpoint, per-page billing); use it in the Vision section. It transcribes the page verbatim into `vision_description`.

## Tasks

Advanced-mode-only job queue. See [batch-ocr.md](batch-ocr.md) for batch task details.

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/tasks` | List all tasks |
| POST | `/api/tasks` | Create task. Body: `{task_type, config}` |
| PATCH | `/api/tasks/{id}` | Update task (reorder, rename) |
| DELETE | `/api/tasks/{id}` | Delete task |
| GET | `/api/tasks/candidates` | Candidate document counts per task type |
| GET | `/api/tasks/index-plan` | Lazy indexing route and cost preview. Params: `strategy`, `limit`, `gemini_provider_id` |
| GET | `/api/tasks/candidates/scope` | Candidate count for batch OCR tasks at a cumulative scope level. Params: `task_type`, `scope` |
| GET | `/api/tasks/candidates/compress` | How many images exceed the compress threshold. Param: `threshold` (px, default 1024) |
| POST | `/api/tasks/stop-all` | Stop all running tasks |
| POST | `/api/tasks/{id}/run` | Start task in background |
| POST | `/api/tasks/{id}/stop` | Stop running task |
| POST | `/api/tasks/{id}/resume-batch` | Resume stopped batch job (reuse existing remote job id) |
| GET | `/api/tasks/{id}/batch-result` | Download raw JSONL results file saved during last batch run |
| GET | `/api/tasks/{id}/logs` | Task log entries. Param: `limit` (default 200) |

Task types: `index_documents` · `index_unindexed` · `sync_library` · `reclassify_unclassified` · `reclassify_all` · `recluster` · `embed_missing` · `fix_quality` · `batch_ocr_mistral` · `batch_ocr_gemini` · `batch_analysis_gemini` · `cleanup_missing` · `compress_images`

Runners and the type→runner dispatcher live in [`services/task_runners.py`](../backend/app/services/task_runners.py); `routers/tasks.py` only exposes the endpoints above.

`index_documents` is the primary lazy task. Its `strategy` is
`mistral_gemini`, `local_gemini`, or `gemini_complete`; it reuses stored text,
skips completed analysis, generates embeddings, and preserves classification.
Direct OCR/index and embedding-repair types remain legacy-compatible.

`embed_missing` scans the whole archive for analyzed docs (summary present) that lack a ChromaDB embedding and builds the vectors locally (free, no AI provider). Candidate count is logged at start. Embeddings are also generated automatically after every analysis completion (indexer pipeline, reclassify, Gemini batch analysis, Mistral/Gemini batch OCR+analysis, and Lab save).

## Indexing

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/indexing/document/{id}` | Queue OCR+analysis for a single document (background) |
| POST | `/api/indexing/batch` | Queue OCR+analysis for pending docs. Param: `limit` (default 50) |
| POST | `/api/indexing/reclassify/{id}` | Re-run AI Analysis only on one document (background); resets `manually_classified=false` |
| POST | `/api/indexing/suggest-type/{id}` | Ask LLM to suggest top-3 types for this document. Returns `{suggestions: [{type, confidence, reason}], existing_types: string[]}`. Uses existing DB types as hints. |
| GET | `/api/indexing/status` | `{total, pending, done, error}` — used by IndexingBadge |
| POST | `/api/indexing/dispatch-quality` | Background-fix every document with one quality gap. Body: `{quality}` — `no_ocr` (full OCR+analysis), `no_embedding` (embed only), `no_analysis`/`no_summary`/`no_tags`/`no_category` (re-run analysis). Synchronous per-doc path; the `fix_quality` task is the batch equivalent |

## Lab (OCR calibration — ephemeral, see [lab-mode.md](lab-mode.md))

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/lab/methods` | `{ocr_methods[], worker_available}` — local engines + easyocr-worker reachability |
| GET | `/api/lab/worker-status` | Live compute-worker health check `{worker_available, worker_reachable, worker_url}` (`methods` reports the cached view) |
| POST | `/api/lab/ocr` | `{doc_id, method}` (`tesseract`\|`easyocr`) → `{method, text, ms}` |
| POST | `/api/lab/vision` | `{doc_id, provider_id}` → `{provider_id, name, text, cost, ms}` (vision model as verbatim transcriber) |
| POST | `/api/lab/analyze-text` | `{doc_id, provider_id, text}` → immediate metadata-only analysis with a text-capable model |
| POST | `/api/lab/judge` | `{doc_id, provider_id, use_image, candidates[]}` → `{rankings[], best, summary, cost, ms}` (premium provider ranks transcriptions) |
| POST | `/api/lab/save` | Persist a chosen transcription + extracted fields onto the document, then **re-embed** it (`indexer._run_embedding`) so search reflects the edit. `save_classification` also writes type/confidence and clears `manually_classified` |

The three transform endpoints below are the only **destructive** Lab routes — they rewrite the
source file on disk, unlike the ephemeral OCR/vision calls above.

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/lab/{id}/image-info` | Source image dimensions/size, for sizing the crop UI. 404 if the file is missing on disk, 400 if unreadable |
| POST | `/api/lab/{id}/preview-transform` | Render a crop/scale/quality/rotation preview **without touching the file**. Returns `{image_b64, width, height, file_size}` |
| POST | `/api/lab/{id}/apply-transform` | **Overwrites the source file in place** with the transform, then refreshes `file_size`/`file_hash`/`updated_at` and regenerates the thumbnail. Returns `{ok, doc_id, width, height, file_size}` |

## Health

`GET /api/health` → `{status: "ok", version: "0.1.0"}`

## Static Files

`/thumbnails/{document_id}.jpg` — document thumbnail (served by FastAPI StaticFiles)

## OCR Worker (`compute/`, port 8001)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Lists available engines |
| POST | `/ocr` | OCR file. Params: `engine` (`auto`/`tesseract`/`easyocr`), `languages` (e.g. `rus+fra+eng`). Returns `{text, pages, engine}` |
