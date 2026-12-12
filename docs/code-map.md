# Code Map — DocIntel

Quick index for LLM navigation. Start with **Start Here For** and **If You
Change X**; do not read the full file unless the owner is still unclear. Open
the linked subsystem doc next, then inspect only the listed source files.

## Start Here For...

Use this section to jump straight to the likely owner files for a task.

| Task | Start here |
|------|------------|
| Upload flow | `backend/app/routers/upload.py`, `backend/app/services/storage.py`, `backend/app/services/indexer.py`, `frontend/src/components/documents/UploadZone.tsx` |
| Search / Ask mode | `backend/app/routers/search.py`, `backend/app/services/search_query.py`, `backend/app/services/qa.py`, `frontend/src/components/search/`, `frontend/src/pages/home/HomePageAIMode.tsx` |
| Document viewer / metadata editing | `frontend/src/components/documents/DocumentViewer.tsx`, `MetadataTab.tsx`, `TextTab.tsx`, `DevTab.tsx`, `backend/app/routers/documents.py` |
| OCR / indexing pipeline | `backend/app/services/indexer.py`, `ocr.py`, `pdf_extract.py`, `docx_extract.py`, `text_extract.py`, `ai_vision.py`, `ai_analysis.py` |
| Batch OCR / batch analysis | `backend/app/services/batch_ocr.py`, `batch_ocr_mistral.py`, `batch_ocr_gemini.py`, `batch_analysis.py`, `frontend/src/components/tasks/` |
| Lazy indexing plan | `backend/app/services/indexing_plan.py`, `task_runners.py`, `frontend/src/components/tasks/CreateTaskModal.tsx` |
| Classification / reclassification | `backend/app/services/batch_analysis.py`, `task_runners.py`, `services/ai_analysis.py` (`CLASSIFICATION_SYSTEM`) |
| Admin library actions | `backend/app/routers/admin.py`, `admin_library.py`, `frontend/src/components/admin/tabs/IndexingTab.tsx` |
| AI provider setup / model picking | `backend/app/routers/admin_providers.py`, `backend/app/services/provider_models.py`, `backend/app/services/arena_ratings.py`, `frontend/src/components/admin/tabs/AITab.tsx`, `frontend/src/components/admin/tabs/ai/` |
| Model capability flags | `backend/app/services/provider_capabilities.py`, `backend/app/models.py` (`AIProvider.capabilities`), `frontend/src/components/admin/tabs/ai/ProviderSettingsPanel.tsx` |
| Tasks panel / background jobs | `backend/app/routers/tasks.py`, `backend/app/services/task_runners.py`, `task_runtime.py`, `frontend/src/components/tasks/TasksPanel.tsx` |
| Folder browser | `backend/app/routers/documents.py`, `backend/app/services/folder_tree.py`, `frontend/src/components/documents/FolderTreeView.tsx`, `frontend/src/pages/home/HomePageFolderResults.tsx` |
| Duplicate detection | `backend/app/services/duplicates.py`, `backend/app/services/task_runners.py` (`_find_duplicates`), `backend/app/routers/documents.py` (`/duplicates`), `frontend/src/pages/home/HomePageDuplicatesResults.tsx`, `frontend/src/components/documents/DuplicatePairCard.tsx`. See [duplicates.md](duplicates.md) |
| OCR Lab | `backend/app/routers/lab.py`, `backend/app/services/lab.py`, `frontend/src/pages/LabPage.tsx`, `frontend/src/pages/lab/` |
| Backups / restore | `backend/app/routers/admin_backups.py`, `backend/app/services/db_backup.py`, `frontend/src/components/admin/tabs/BackupTab.tsx`, `backend/backup.py` |
| Deployment / k8s | `deploy/`, `backend/Dockerfile`, `frontend/Dockerfile`, `.github/workflows/build.yml`, `docs/deployment.md` |

## Key Entry Points

These are the files most often worth opening first.

| Area | Primary entry point | Usually inspect next |
|------|---------------------|----------------------|
| Backend app startup | `backend/app/main.py` | `config.py`, `database.py`, relevant router |
| Document CRUD / tree | `backend/app/routers/documents.py` | `schemas.py`, `services/folder_tree.py` |
| Search API | `backend/app/routers/search.py` | `services/search_query.py`, `services/qa.py` |
| Admin API | `backend/app/routers/admin.py` | the relevant `admin_*.py` router |
| Indexing pipeline | `backend/app/services/indexer.py` | OCR / Vision / Analysis services |
| Task execution | `backend/app/routers/tasks.py` | `services/task_runners.py`, `task_runtime.py` |
| Frontend app shell | `frontend/src/App.tsx` | `pages/HomePage.tsx`, `pages/LabPage.tsx` |
| Home screen orchestration | `frontend/src/pages/HomePage.tsx` | `pages/home/`, `components/search/`, `components/documents/` |
| Admin UI shell | `frontend/src/components/admin/AdminPanel.tsx` | the relevant tab in `components/admin/tabs/` |
| Tasks UI | `frontend/src/components/tasks/TasksPanel.tsx` | `TaskCard.tsx`, `CreateTaskModal.tsx`, `taskConfig.ts` |

## If You Change X, Also Check Y

These are the common cross-file links that save unnecessary grep.

- Upload or library ingestion: also check `backend/app/services/storage.py`, `backend/app/services/indexer.py`, and `frontend/src/components/documents/UploadZone.tsx`.
- Search ranking or Ask retrieval: also check `backend/app/services/search_query.py`, `backend/app/services/qa.py`, and `frontend/src/components/search/AIAnswer.tsx`.
- OCR behavior: also check `backend/app/services/indexer.py`, `backend/app/services/ocr.py`, and the relevant extraction helper (`pdf_extract.py`, `docx_extract.py`, or `text_extract.py`).
- Vision or analysis fields: also check `backend/app/services/ai_common.py`, `backend/app/services/indexer.py`, and `backend/app/models.py`.
- Document type labels or icons: also check `frontend/src/components/documents/typeIcons.ts`, `backend/app/services/type_icon_suggestion.py`, and `backend/app/services/recluster.py`.
- Task types or task status handling: also check `backend/app/services/task_runners.py`, `backend/app/services/task_runtime.py`, `frontend/src/components/tasks/taskConfig.ts`, and `frontend/src/components/tasks/CreateTaskModal.tsx`.
- Lazy routing or cost estimates: also check `backend/app/services/indexing_plan.py`, `backend/app/routers/tasks.py` (`/index-plan`), and `docs/processing-map.md`.
- Folder tree behavior: also check `backend/app/services/folder_tree.py`, `frontend/src/pages/home/HomePageFolderResults.tsx`, and `frontend/src/components/documents/FolderTreeView.tsx`.
- Duplicate scoring or the `find_duplicates` task: also check `backend/app/services/embeddings.py` (`get_vectors`), `backend/app/models.py` (`Document.image_phash`, `DocumentDuplicate`), and [docs/duplicates.md](duplicates.md) for the max-not-average and threshold rationale.
- Admin sync / cleanup semantics: also check `backend/app/services/storage.py`, `backend/app/services/embeddings.py`, and the hard-delete gotchas below.
- AI provider settings: also check `backend/app/models.py`, `backend/app/services/provider_models.py`, `backend/app/services/arena_ratings.py`, and `frontend/src/components/admin/tabs/ai/`.
- Vision eligibility: use `provider_capabilities.py`; do not add provider-type allowlists in UI or routers.
- Deployment values or image tags: also check `deploy/helm/my-documents-archive/values.yaml`, `.github/workflows/build.yml`, and `docs/deployment.md`.

## Directory Tree

```
backend/          FastAPI Python backend (main app)
compute/          External OCR microservice (optional, runs on separate machine)
frontend/         React + Vite + TypeScript UI
docs/             Architecture docs (you are here)
deploy/           Helm chart + ArgoCD Application for k3s deployment
.github/workflows/ CI: build images → GHCR → bump tags → push `deploy` branch
```

## Backend (`backend/app/`)

| File | Responsibility |
|------|---------------|
| `run.py` | Dev entry point (`python run.py` → uvicorn on :8000) |
| `main.py` | FastAPI app factory, CORS, startup hooks (incl. `recover_running_tasks()` — auto-resumes/stops orphaned `Task` rows left "running" by an unclean restart), thumbnail static mount |
| `config.py` | All settings (pydantic-settings); `settings` singleton |
| `database.py` | SQLAlchemy engine, `SessionLocal`, `get_db()`, `init_db()` |
| `models.py` | ORM models. Processing provenance lives here: `Document.ocr_model`/`analysis_model`, classification fields, `Document.image_phash`, `DocumentDuplicate` (cached pair scores), `AIProvider.capabilities`, `Task.config`/`result_summary` |
| `schemas.py` | Pydantic request/response schemas for all endpoints |
| `routers/documents.py` | CRUD — prefix `/api/documents`. `DELETE /{id}` hard-deletes (see gotchas) and also cleans up any `document_duplicates` rows referencing it. `/tags`, `/tree`, and `/duplicates` must stay registered before `/{id}` |
| `services/folder_tree.py` | `build_folder_tree(db)` — groups documents by `filepath` directories into a nested `FolderTreeNode`. Powers `GET /api/documents/tree` |
| `routers/upload.py` | File upload endpoint — prefix `/api/upload` |
| `routers/search.py` | Search endpoints — prefix `/api/search`: fulltext/semantic/hybrid, `/embedded-ids`, `/quality-counts`, `/ask` (thin wrapper over `qa.py`) |
| `services/search_query.py` | Query helpers shared by search + `/ask`: `_parse_query`, `_apply_text_filter`, `_highlight`, `_merge_hybrid`, `_semantic_scored`, `_fulltext_ids`, `_expand_fulltext_query` (Cyrillic↔Latin) |
| `services/qa.py` | `/ask` pipeline: `_DEPTH_CFG`, hybrid retrieval, `build_context()`/`build_prompts()`, `answer_question()`, `AskDebug` trace (`?debug=true`) |
| `routers/admin.py` | **Aggregator** — mounts the six `admin_*` sub-routers under `/api/admin`. Start here, then jump to the right sub-router below |
| `routers/admin_library.py` | Stats, sync, batch-index, reclassify-all/unclassified, log (+ `_log` helper) |
| `routers/admin_folders.py` | Watched-folder CRUD: list / add / remove / toggle |
| `routers/admin_providers.py` | AI providers CRUD, model listing, arena ratings, and `/providers/export`+`/import` (full config **including API keys**). See [ai-usage.md](ai-usage.md) |
| `routers/admin_settings.py` | App settings key-value get/upsert, plus custom type icons/names (`/type-icons`, `/type-names`, `/update-type-icons`) |
| `routers/admin_backups.py` | DB backup list / create / download / upload / restore + retention setting (advanced users) |
| `routers/admin_usage.py` | AI usage ledger (super-user screen): rows, summary, pivot, clear. See [ai-usage.md](ai-usage.md) |
| `services/db_backup.py` | List/create/restore SQLite backups from the `backup.py` sidecar; restore = atomic swap + `.pre-restore` snapshot; `get_keep_count()` retention; `resolve_backup()` = traversal-guarded lookup (download + restore); `import_backup()` = validate an uploaded DB and store it as `<prefix>.uploaded-<ts>` (listed, never restored/rotated); `delete_uploaded_backup()` removes only those |
| `services/storage.py` | Hashing, MIME detection, library scan, uploads to `YYYY/MM/`. `SUPPORTED_EXTENSIONS`/`_MIME_TYPES` = the upload/sync allowlist; `infer_document_date()`; `check_library_accessible()` aborts sync when the disk is offline |
| `services/thumbnails.py` | Generate JPEG thumbnails (Pillow + pdf2image) |
| `services/ocr.py` | OCR extraction: local Tesseract or external worker. `extract_text()` → `(text, engine)`. PDFs try `pdf_extract` first, rasterize+OCR only if that fails |
| `services/pdf_extract.py` | Native PDF text-layer extraction (`pypdf`, no OCR): `extract_pdf_text()` returns `None` below `MIN_TEXT_LENGTH` so the caller falls back to OCR |
| `services/docx_extract.py` | Native `.docx` extraction (`python-docx`): paragraphs + table cells. Stored with `ocr_model="native"` |
| `services/text_extract.py` | Native `.txt` read: UTF-8 (BOM-tolerant) with latin-1 fallback. Stored with `ocr_model="native"` |
| `services/ai_analysis.py` | AI Analysis → summary, title, type (+confidence), tags, language, org, amount. `coerce_analysis_fields()` shared with vision; `suggest_document_types()` for the UI picker; `run_text()` for the lab judge |
| `services/ai_common.py` | Shared provider helpers: `strip_code_fences()`, `parse_llm_json()`, `update_provider_stats()`, `SyntheticProvider`, `DOCUMENT_TYPES_BLOCK` (canonical taxonomy) |
| `services/ai_vision.py` | Vision calls and prompts. `load_document_pages()` stacks up to 3 PDF pages; `VISION_FULL_PROMPT` (legacy, classifies) vs `VISION_METADATA_PROMPT` (no classification) |
| `services/lab.py` | Immediate (non-Batch) OCR, vision, text analysis, judge, and the destructive image transforms. See [lab-mode.md](lab-mode.md) |
| `log_filters.py` | `SuppressNoisyPaths` logging filter (drops `/api/tasks` + `/api/health` from access log); referenced by `log_config.json` |
| `services/embeddings.py` | sentence-transformers (multilingual MiniLM) + ChromaDB: `embed_document()`, `search_similar()`, `search_similar_scored()` (ids + cosine distance), `collection_count()`, `embedded_ids()`, `get_vectors()` (raw vectors by id, for pairwise cosine similarity — used by duplicate detection), `delete_document()` |
| `services/duplicates.py` | Duplicate detection scoring: `compute_phash()`/`image_score()` (pHash Hamming similarity of first-page thumbnails), `text_score()` (cosine similarity of text embeddings), `combine_scores()` (max, not average — see [duplicates.md](duplicates.md)), `backfill_missing_hashes()`, `compute_new_pairs()` (writes `document_duplicates`) |
| `services/pricing.py` | `estimate_cost(model, tokens_in, tokens_out)` — static per-token price table; returns 0.0 for unknown models |
| `services/provider_models.py` | `fetch_models(provider_type, api_key, base_url)` — lists models from a provider's API |
| `services/provider_capabilities.py` | Per-model text/vision/OCR/analysis/batch capability inference plus manual `extra_params.capabilities` overrides |
| `services/indexing_plan.py` | Read-only lazy indexing preview: skips completed analysis, counts routing buckets, freezes candidate ids, and estimates Batch cost. Also `is_blank_photo()` (image with no readable OCR text) |
| `services/__init__.py` | Registers HEIC/HEIF support in Pillow (`pillow-heif`) for every service that opens images |
| `services/arena_ratings.py` | LM Arena leaderboard star ratings: `get_cached(db)` / `refresh_ratings(db)`; cached in DB, surfaced in the AI tab model picker |
| `services/type_icon_suggestion.py` | LLM-assigned Lucide icons for custom types: `suggest_icons_for_types()` (conflict retry, max 5), `get_pending_custom_types()`. Persists AppSettings `custom_type_icons` |
| `services/indexer.py` | Legacy/per-document pipeline: native text or OCR → thumbnail/vision → analysis → embedding. Owns the `_run_*` step helpers and `_apply_analysis_result`. Bulk lazy routing belongs in `indexing_plan.py` + `task_runners.py`, **not** here |
| `services/recluster.py` | Cluster-based recategorization: clean summaries → embed → silhouette-select k → k-means → LLM names each cluster → apply. Entry point `run_recluster()`; writes `custom_type_icons`/`custom_type_names`. See [recluster.md](recluster.md) |
| `services/watcher.py` | Folder watcher: watchdog Observer that queues indexing for new files in enabled WatchedFolders |
| `routers/indexing.py` | Indexing control — prefix `/api/indexing`: single doc, batch, reclassify, status, suggest-type, dispatch-quality |
| `routers/lab.py` | OCR Lab endpoints — prefix `/api/lab`: methods, worker-status, OCR, vision, text analysis, save, judge, and the destructive `*-transform` routes. See [lab-mode.md](lab-mode.md) |
| `routers/tasks.py` | Task queue endpoints only — prefix `/api/tasks`: CRUD, candidate counts, run/stop/resume-batch/logs/batch-result. Runners live in `task_runners.py` |
| `services/task_runners.py` | Task dispatcher + startup recovery. `_index_documents` orchestrates the lazy Mistral/local/Gemini routes and preserves classification (photos with no readable text go through the `_describe_photos` Gemini-vision stage, see [processing-map.md](processing-map.md)); also owns the short maintenance runners, incl. `_find_duplicates` (see [duplicates.md](duplicates.md)) |
| `services/image_compress.py` | `compress_images` runner: resize on-disk images past a long-side threshold; `count_compress_candidates()` feeds the create-form counter |
| `services/task_runtime.py` | Shared runner helpers (`log_task`, `is_stopped`, `set_progress`, `finish`), each on its own short-lived session |
| `services/batch_ocr.py` | Shared batch helpers only, no runner logic: `_scope_filter()` (re-OCR scope 1–4), `_needs_vision(doc)` (no text → vision; existing text → cheaper text-only), `GEMINI_BATCH_BASE`. See [batch-ocr.md](batch-ocr.md) |
| `services/batch_ocr_mistral.py` | `run_batch_ocr_mistral()`: submit → poll → write text back. `.docx`/`.txt` are extracted natively and excluded from the JSONL (`result_summary["native"]`). See [batch-ocr.md](batch-ocr.md) |
| `services/batch_ocr_gemini.py` | `run_batch_ocr_gemini()`: submit → poll → write OCR/analysis back, per-doc vision vs text-only via `_needs_vision()`. Also the engine behind `_fix_quality()`'s analysis gaps. See [batch-ocr.md](batch-ocr.md) |
| `services/batch_analysis.py` | Gemini text-only Batch engine: full / `metadata_only` / `classification_only`. Requires existing text — finishes `processed: 0` rather than uploading an empty batch. See [batch-ocr.md § Empty batches](batch-ocr.md#empty-batches-and-error-visibility) |
| `services/usage.py` | `record_usage(...)` — one row into the `ai_usage` ledger, called by every model call site. Own session; never raises. See [ai-usage.md](ai-usage.md) |

## Compute (`compute/app/`)

| File | Responsibility |
|------|---------------|
| `main.py` | FastAPI OCR worker — `/ocr` (POST) and `/health` (GET); engines detected at startup via `_probe()` subprocess (isolates native DLL crashes from the main process); see [compute-worker.md](compute-worker.md) |

## Frontend (`frontend/src/`)

| Path | Responsibility |
|------|---------------|
| `main.tsx` | React root mount |
| `App.tsx` | Root component: language context + `BrowserRouter` routes (`/` home, `/lab/:id` OCR Lab) |
| `vite.config.ts` | Vite config incl. `VitePWA()` — manifest + service worker for installable PWA. See [pwa.md](pwa.md) |
| `public/pwa-192.png`, `public/pwa-512.png` | PWA manifest icons, rasterized from `public/icon.svg`. See [pwa.md](pwa.md) |
| `index.css` | Global CSS variables (design tokens), resets, utilities |
| `i18n/en.ts` | English strings (source of `Translations` type) |
| `i18n/ru.ts` | Russian strings |
| `i18n/fr.ts` | French strings |
| `i18n/index.ts` | `Lang` type (`"en" \| "ru" \| "fr"`), `LangContext`, `useT()` hook |
| `types/index.ts` | All TypeScript interfaces (`Document`, `SearchResult`, etc.) |
| `api/client.ts` | Thin `fetch` wrapper (`api.get/post/patch/delete/upload`) |
| `api/documents.ts` | Typed API calls for documents, search, upload, admin |
| `components/layout/Header.tsx` | Top nav: logo, language switcher, dark/light theme toggle (persisted in localStorage), admin gear icon |
| `components/ui/Button.tsx` | Button component (primary/secondary/ghost/danger, sizes) |
| `components/ui/Modal.tsx` | Accessible modal overlay |
| `components/search/SearchBar.tsx` | Search input + mode pills (fulltext/semantic/hybrid/ask) + voice input (Web Speech API, language follows UI lang) + year/language quick-filter chips |
| `components/search/FilterDropdown.tsx` | Reusable filter dropdown used by the search toolbar |
| `components/search/AIAnswer.tsx` | AI Q&A result card: answer text + source document list. In debug mode shows a "Query log" button opening `AskDebugModal` |
| `components/search/AskDebugModal.tsx` | Advanced-mode modal for the per-request `/ask` retrieval trace (semantic ranking + weights, fulltext hits, the LLM prompt, timings). Only the last request is held, in `aiAnswer.debug` |
| `components/documents/DocumentCard.tsx` | List row + grid tile. Name is `doc.title \|\| doc.filename`. `ProcessingBadge` shows the highest tier reached: pending → local OCR → AI text recognition → full AI analysis |
| `components/documents/typeIcons.ts` | `document_type` slug → lucide icon (`iconForType()`, keyword fallbacks). `setCustomTypeIcons()`/`setCustomTypeNames()` cache recluster output; `labelForType(type, lang)` resolves display labels. Also `isWordDoc()`/`isTextDoc()` format helpers |
| `components/documents/UploadZone.tsx` (+`.css`) | Drag-and-drop upload. The "paste text" toggle wraps typed text in a `File(…, "<title>.txt")` and reuses the same upload path — no separate backend endpoint |
| `components/documents/FolderTreeView.tsx` (+`.css`) | Explorer-style folder browser: recursive `FolderTreeNode` tree, rendering each folder's documents via `DocumentCard` in the current `viewMode` once expanded |
| `components/documents/DocumentViewer.tsx` | Document detail modal **shell**: canvas/zoom/pan/crop, tab switcher, keyboard shortcuts. Preview branches PDF → iframe, `.docx` → text, image → canvas. Tab bodies live in `MetadataTab`/`TextTab`/`DevTab`. Delete dispatches `docintell:library-changed` |
| `components/documents/MetadataTab.tsx` | Preview tab: type badge (renders `TypePicker`), tags (chips + `TagInput` to add one), language/org/person/date/amount, path/filename/added/size |
| `components/documents/TagInput.tsx` | Inline "add tag" control on `MetadataTab`: lazy-fetches `GET /api/documents/tags` (all distinct tags in the library) on first open, shows matching existing tags as clickable suggestions to keep the taxonomy consistent, or accepts a free-form new tag |
| `components/documents/TextTab.tsx` | Text tab: AI Vision description (if any) + OCR text |
| `components/documents/DevTab.tsx` | Dev tab: pipeline status dots (OCR/Vision/Analysis/Embedding), model attribution, costs, Reindex/Reclassify actions |
| `components/documents/TypePicker.tsx` | Inline type picker on the type badge: fetches LLM suggestions on click, lets user pick from top-3 or enter a free-form type (+ `formatTypeName`) |
| `components/admin/AdminPanel.tsx` | Admin modal **shell**: sidebar tabs, renders one tab component |
| `components/admin/tabs/IndexingTab.tsx` | Stats grid + Sync / Batch / Re-classify / "Classify unclassified" buttons (incl. `StatCard`). Shows `unclassified` count as a danger card, the resolved `library_path`, and the last sync's added/removed counts. |
| `components/admin/tabs/SourcesTab.tsx` | Watched-folder list: add / remove / toggle |
| `components/admin/tabs/AITab.tsx` | **Shell** for the AI tab: Vision toggle, Update Ratings, three `ProviderSection`s (Analysis / Vision / Premium-Judge), and Export/Import of the full provider config (incl. API keys). Sub-components live in `tabs/ai/` |
| `components/admin/tabs/ai/aiUtils.ts` | Constants + formatters (`fmtTokens`, `blendedPrice`, …) + `lookupModelRating` + add-form name helpers |
| `components/admin/tabs/ai/ModelPicker.tsx` | Searchable/sortable model list with ratings & pricing |
| `components/admin/tabs/ai/RatingStars.tsx` | Star display for a model's arena rating |
| `components/admin/tabs/ai/AddProviderForm.tsx` | Add-provider form: pick type/key, fetch models, save |
| `components/admin/tabs/ai/ProviderRow.tsx` | One provider row: reorder, inline model edit, settings, toggle, delete |
| `components/admin/tabs/ai/ProviderSettingsPanel.tsx` | Per-provider fine-tuning (Mistral image policy; temperature/max_tokens for chat) |
| `components/admin/tabs/ai/ProviderSection.tsx` | Section wrapper: provider list + add form for one task type |
| `components/admin/tabs/LogTab.tsx` | Recent indexing log entries with a minimum-severity filter (`trace`→`error`) over each row's `level` |
| `components/admin/tabs/BackupTab.tsx` | DB backups list + download + upload (adds to the list, no restore) + restore + retention count (`backup_keep`, editable). **Advanced-mode-only** tab (gated in `AdminPanel.tsx`) |
| `components/admin/tabs/UsageTab.tsx` (+`.css`) | Super-user AI usage screen (**advanced-mode-only**): summary cards, bar charts, row×col×metric pivot, recent calls, clear. See [ai-usage.md](ai-usage.md) |
| `public/icon.svg` | App icon — browser favicon (`index.html`) and header logo mark (`Header.tsx`) |
| `components/ui/IndexingBadge.tsx` | Header badge showing pending OCR count (live polls `/api/indexing/status`) |
| `components/ui/KeyboardHelp.tsx` | Keyboard shortcuts modal (triggered by `?`) |
| `hooks/useKeyboard.ts` | Keyboard shortcut binding hook (ignores input focus) |
| `hooks/useImageEdit.ts` | Image transform state for DocumentViewer: fetch image info, preview/apply rotate-crop-deskew via the lab transform endpoints |
| `hooks/useSearchHistory.ts` | Recent-queries history per mode (`search`/`ask`), persisted in localStorage (`docintell:search_history:*`, max configurable via `docintell:prefs:search_history_max`) |
| `components/documents/imgSrc.ts` | `resolveImgSrc()`: prefer a transform-preview base64 image over the raw thumbnail/file URL |
| `components/documents/DuplicatePairCard.tsx` (+`.css`) | One duplicate-pair card: two `DocumentCard`s side by side, `combined_score` badge (image/text breakdown in the tooltip), and a per-side quick-delete button (plain click arms a 3s hint, Ctrl/Cmd+click deletes immediately, no confirm dialog). See [duplicates.md](duplicates.md) |
| `contexts/AdvancedModeContext.tsx` | Boolean context for "advanced user mode" — persisted in localStorage; enables OCR Tuning button and Tasks panel |
| `components/tasks/TasksPanel.tsx` | Task management panel (advanced mode only) **orchestrator**: state, polling, drag-reorder; renders `TaskCard`/`CreateTaskModal`/`TaskLogsModal`/`BatchMonitorModal`/`TasksEmpty` |
| `components/tasks/taskConfig.ts` | Task-type constants shared by the panel: labels, per-type config (limit/scope/provider/doc-URL), `formatDuration()` |
| `components/tasks/TaskCard.tsx` | One task's grid card: status/progress/result, drag handle, run/stop/delete/logs actions |
| `components/tasks/CreateTaskModal.tsx` | Create-task form: type picker, per-type config fields (limit/scope/recluster clusters/batch provider+poll interval/compress threshold) |
| `components/tasks/TaskLogsModal.tsx` | Task log viewer with live polling while running |
| `components/tasks/BatchMonitorModal.tsx` | Batch-task-specific monitor: job ID, resume, result download |
| `components/tasks/TasksEmpty.tsx` | Empty state for the tasks grid |
| `components/tasks/TasksPanel.css` | Styles for task cards, badges, progress bars, create form, logs modal |
| `pages/HomePage.tsx` | Main page **orchestrator**: search/ask state, effects, keyboard shortcuts (`1`/`2`/`3`), layout; renders the four `home/` pieces. Owns `flatTreeDocs` (DFS) for prev/next in the folder browser — opening a tree doc re-fetches the full `Document`, since the tree payload omits text fields |
| `pages/home/HomePageToolbar.tsx` | Result count, directory/category chips, quality filter + dispatch, sync/upload, view-mode toggle (List/Grid/Folders/Duplicates). `layoutMode` (`flat`/`folders`/`duplicates`) is independent of `viewMode` (list/grid, only meaningful for `flat`) |
| `pages/home/HomePageAIMode.tsx` | AI ask mode content: progress steps, `AIAnswer`, or the ask-mode hint |
| `pages/home/HomePageResults.tsx` | Regular (flat) search results: loading skeleton, empty state, or the list/grid of `DocumentCard`s. Shown when `layoutMode === "flat"` |
| `pages/home/HomePageFolderResults.tsx` | Folder-browse results: loading skeleton / empty state / `FolderTreeView`. Shown when `layoutMode === "folders"`; tree comes from `GET /api/documents/tree`, fetched once and refetched on `docintell:library-changed` |
| `pages/home/HomePageDuplicatesResults.tsx` | Duplicates view: paginated `DuplicatePairCard` list sorted by score, "Scan for Duplicates" button (creates+runs a `find_duplicates` task directly, polls until done), "Load more". Shown when `layoutMode === "duplicates"`. See [duplicates.md](duplicates.md) |
| `pages/LabPage.tsx` | OCR Lab screen (`/lab/:id`) **orchestrator**: layout + image toolbar wiring only. All state lives in the `pages/lab/` hooks below. See [lab-mode.md](lab-mode.md) |
| `pages/lab/useLabExperiments.ts` | Lab's core state: document + provider catalogue, derived vision/text/premium provider lists, accumulated `LabResult`s, and the OCR/vision/text-analysis/save/judge handlers |
| `pages/lab/useFloatingModal.ts` | Which result the floating full-text modal shows, plus its drag position |
| `pages/lab/useLabKeyboard.ts` | Lab shortcuts (zoom, rotate, scale presets, crop toggle, Esc/Enter edit cycle). Listener registered once; handler kept in a ref refreshed each render |
| `pages/lab/labUtils.ts` | `formatMs`, `formatFileSize`, `uid` |
| `pages/lab/useImageTransform.ts` | Zoom + pan for the lab image canvas: wheel-zoom at cursor, button zoom, fit-on-load, drag-to-pan. Owns its wheel/pan listeners; exposes `zoomRef` for the page's crop overlay. Extracted from `LabPage.tsx`. |
| `pages/lab/useLogs.ts` | Activity-log hook (append + auto-scroll) for the panel |
| `pages/lab/usePanelResize.ts` | Draggable right-panel width hook (persists to localStorage) |
| `pages/lab/FieldChips.tsx` | Chips summarising extracted structured fields |
| `pages/lab/ResultsList.tsx` | List of OCR/vision results with save/expand/remove |
| `pages/lab/JudgePanel.tsx` | Premium "judge" section: pick providers, compare, verdicts |
| `pages/lab/FloatingTextModal.tsx` | Draggable floating modal showing one result's full text |

## Deployment (k3s + ArgoCD + GHCR)

Platform contract lives in [excluded-from-analysis/k3s-platform-deployment.md](excluded-from-analysis/k3s-platform-deployment.md) (**read-only spec — don't read/edit during normal dev**). GitOps: push to `main` → GitHub Actions builds images → GHCR → bumps Helm tags → force-pushes `deploy` branch → ArgoCD syncs.

| File | Responsibility |
|------|---------------|
| `backend/Dockerfile` | Backend image: Python + Tesseract(rus+fra+eng) + poppler + libmagic. Context = repo root. CMD passes `--log-config /app/log_config.json` |
| `backend/log_config.json` | Uvicorn logging config for k8s: `HH:MM:SS.mmm` timestamps, `huggingface_hub` suppressed to ERROR, noisy-path filter for access log |
| `backend/backup.py` | DB-backup sidecar: every 5 min (if DB changed) writes a consistent `sqlite3.backup()` copy to the NAS root, rotating the N newest (`docintell.db.backup.1/.2/...`) — N is read live from `AppSettings.backup_keep` each run, falling back to `BACKUP_KEEP` env var |
| `frontend/Dockerfile` | Frontend image: Vite build → nginx static. Context = repo root |
| `frontend/nginx.conf` | nginx SPA history fallback (`/api`,`/thumbnails` routed by ingress, not here) |
| `.dockerignore` | Excludes node_modules, `library/`, DBs, caches from build contexts |
| `.github/workflows/build.yml` | CI: build backend+frontend → GHCR (tag=sha) → `yq` bump `values.yaml` → force-push `deploy` |
| `deploy/argocd/application.yaml` | ArgoCD Application; tracks `deploy` branch, namespace `my-documents-archive` |
| `deploy/helm/my-documents-archive/values.yaml` | Only file CI mutates (`image.*.tag`). NAS source, storage sizes, `stripApiPrefix: false`, `ingress.host` (nip.io), `ingress.tls`, `ingress.certIssuer` |
| `deploy/helm/.../templates/backend-deployment.yaml` | Backend: `Recreate`, single replica. Nested mounts: SMB NAS at `/data/library`, local-path PVC overlays `/data/library/.docintell` (keeps SQLite/Chroma off CIFS) |
| `deploy/helm/.../templates/smb-nas.yaml` | SMB CSI PV+PVC for the NAS document library (`//192.168.1.91/Data/my-documents-archive`) |
| `deploy/helm/.../templates/state-pvc.yaml` | local-path PVC for derived state (DB, Chroma, thumbnails, HF cache) |
| `deploy/helm/.../templates/ingress.yaml` | Traefik ingress: `/api`+`/thumbnails`→backend (no strip), `/`→frontend. Optional TLS via cert-manager (controlled by `ingress.tls`) |
| `deploy/helm/.../templates/{frontend-deployment,*-service,_helpers}.yaml` | Frontend Deployment, Services, name/label/image helpers |
| `deploy/k8s/cert-manager/home-ca.yaml` | One-time cluster resource: creates a local CA (10-year self-signed root) and exposes it as `ClusterIssuer: home-ca`. Apply manually before pushing TLS-enabled Helm values. Export CA cert and install on devices once. |

**Human-only steps** (cluster access; see [deployment.md](deployment.md)): first build to populate GHCR → make packages public → install SMB CSI driver → create `my-documents-archive-smb-creds` secret → `kubectl apply` the ArgoCD Application → install cert-manager + apply `home-ca.yaml` → install `home-ca.crt` on devices. Access via `my-documents-archive.192.168.1.97.nip.io` (no router/hosts config needed). Backfill existing NAS docs via **Admin → Sync**.

## Key Data Flow

```
User uploads file
  → POST /api/upload
  → storage.save_uploaded_file() → library/YYYY/MM/filename
  → Document row inserted (ocr_status=pending, analysis_status=pending)
  → thumbnails.generate_thumbnail() [synchronous, before response]
  → BackgroundTasks: indexer.index_document(doc_id)
      → .docx: services/docx_extract.py — native text (no OCR/Vision/Thumbnail) → straight to Analysis
      → .txt: services/text_extract.py — native text (no OCR/Vision/Thumbnail) → straight to Analysis
      → PDF: services/ocr.py → services/pdf_extract.py first (embedded text layer, no OCR);
        falls back to Tesseract/external worker (all pages) only if no usable text layer
      → scans/images: services/ocr.py: Tesseract or external worker
      → services/ai_vision.py (if enabled): capable model returns text + all analysis
        fields in one JSON → indexer applies them and SKIPS analysis below
      → services/ai_analysis.py: OpenAI/Gemini/DeepSeek/... → summary, title, tags, type, lang, org, amount
        (skipped when vision already produced structured fields)
      → Document updated (analysis_status=done or skipped if no provider)

User searches
  → GET /api/search?query=…&mode=fulltext
  → routers/search.py: SQLite LIKE over ocr_text+filename+summary
  → SearchResponse with highlight snippets

Admin sync
  → POST /api/admin/sync
  → storage.check_library_accessible()  ── 503 abort if disk offline (no deletes)
  → hard-delete docs whose file is missing or inside .docintell (+ their thumbnails)
  → storage.scan_library_for_new_files()  (skips .docintell + hidden dirs)
  → new Document rows inserted (source="sync", date via infer_document_date())
  → BackgroundTasks: index_document() for each new file
  → SyncResponse {found, new_files, removed}

Admin reclassify-all (type-only, cheap)
  → POST /api/admin/reclassify-all
  → BackgroundTasks: indexer.reclassify_pending_batch()
      → filter: summary IS NOT NULL (docs without summary are logged + skipped)
      → one LLM call per doc: existing summary → document_type only
      → old document_type preserved in tags if it changed
      → does NOT touch summary, tags, language, or other fields

Admin reclassify-unclassified (full re-analysis for unclassified only)
  → POST /api/admin/reclassify-unclassified
  → BackgroundTasks: indexer.reclassify_unclassified_batch()
      → filter: document_type in (unclassified, other, NULL) AND manually_classified=False
      → full _run_analysis() call per doc

Admin recluster (cluster-based taxonomy reset)
  → POST /api/admin/recluster
  → BackgroundTasks: recluster.run_recluster()
      → embed all summaries locally → auto-select k via silhouette → k-means
      → LLM names each cluster (type slug + icon)
      → old document_type preserved in tags
```

## Database Location

`library/.docintell/docintell.db` — stays with documents, backed up together.

## Advanced User Mode

Enabled via the **Zap** (⚡) button in the header (persisted to localStorage). When active:
- **OCR Tuning** button appears in DocumentViewer (navigates to `/lab/:id`)
- **Tasks** button appears in the header → opens `TasksPanel`
- **Backup** tab appears in the Admin panel → list/restore DB backups (`BackupTab`)
- **AI Usage** tab appears in the Admin panel → super-user stats/charts/pivot over the `ai_usage` ledger (`UsageTab`)

The super-user screen is gated by Advanced Mode (no separate auth) — same trust model as Backup.

`TasksPanel` shows processing jobs as draggable cards (3-column grid). Task types:
| Type | Description |
|------|-------------|
| `index_documents` | Primary lazy pipeline: reuse text, skip completed analysis, choose Mistral/local/Gemini route, estimate cost, preserve classification |
| `index_unindexed` | OCR + AI analysis for pending documents |
| `sync_library` | Scan library + index new files |
| `reclassify_unclassified` | Gemini Batch classification-only for unclassified docs; manual types and metadata are preserved |
| `reclassify_all` | Gemini Batch classification-only for all eligible non-manual docs |
| `recluster` | Cluster-based recategorization of all analyzed docs (silhouette k-selection + LLM naming) |
| `embed_missing` | Backfill ChromaDB vectors for analyzed docs missing embeddings (`force=true` re-embeds all) |
| `fix_quality` | Fix one quality gap (`no_ocr`/`no_embedding`/`no_analysis`/`no_summary`/`no_tags`/`single_char_tag`/`no_category`). Analysis gaps go through `run_batch_ocr_gemini` with explicit `doc_ids`, so its vision/text routing still covers docs with no text yet |
| `batch_ocr_mistral` | Async batch OCR via Mistral Batch API (50% cheaper) — see [batch-ocr.md](batch-ocr.md) |
| `batch_ocr_gemini` | Async batch OCR + analysis via Gemini Batch Mode (50% cheaper); per-doc hybrid — image only when no OCR text exists yet, otherwise text-only. See [batch-ocr.md](batch-ocr.md) |
| `batch_analysis_gemini` | Text-only analysis via Gemini Batch API; also the engine behind the two reclassify tasks (see `services/batch_analysis.py`) |
| `cleanup_missing` | Soft-delete DB rows whose file no longer exists on disk |
| `compress_images` | Resize on-disk images whose long side exceeds a threshold (`services/image_compress.py`) |
| `find_duplicates` | Perceptual-hash + text-embedding similarity between documents' first pages, cached into `document_duplicates`; incremental by default, `force` re-scores everything (`services/duplicates.py`). See [duplicates.md](duplicates.md) |

Tasks run as FastAPI `BackgroundTasks`, write logs to `task_logs` table, and support soft-stop via a `status="stopped"` flag. The two `batch_ocr_*` tasks are long-running pollers: they submit a remote batch job, then poll every `poll_interval` seconds until the provider finishes (up to 24–48 h).

The create modal presents `index_documents` and classification/maintenance tasks
as primary. Direct OCR/index and embedding-repair cards remain under **Legacy**;
their stored task rows and behavior are intentionally not migrated.

## Planned (not yet implemented)

- Celery/Redis task queue — replaced by FastAPI BackgroundTasks (sufficient for personal app). `config.redis_url` is dead legacy config; nothing reads it.

## Gotchas (save a grep)

- **App settings**: `/api/admin/settings` accepts any key, but the only key the backend actually reads is `enable_ai_vision` (in `services/indexer.py`). `enable_ai_analysis`, `ai_analysis_model`, `ai_vision_model` in `config.py` are env fallbacks, not DB-backed settings.
- **AI providers live in the DB** (`AIProvider` rows, added via Admin UI), not in env. The `*_api_key` fields in `config.py` are only fallback overrides.
- **Tests**: `npm test` from repo root runs all three suites (backend/compute pytest, frontend vitest). See [testing.md](testing.md). Test files live in `backend/tests/`, `compute/tests/`, and `frontend/src/**/*.test.ts`.
- **Compute worker native crash (Windows+conda)**: On miniforge/miniconda, `import easyocr` → `from skimage import io` triggers an OpenBLAS vs MKL DLL conflict when torch (MKL-linked) is already loaded. Exit code `3228369023` (STATUS_ACCESS_VIOLATION), NOT catchable by `except Exception`. Fix: `pip install numpy scipy scikit-image --force-reinstall`. The worker uses `_probe()` (subprocess) at startup to survive this crash in the probe itself. See [compute-worker.md](compute-worker.md).
- **Classification is separate in Tasks**: `reclassify_unclassified` and `reclassify_all` call Gemini Batch with `classification_only=True`; they change only type/confidence/source, exclude `manually_classified=True`, and do not regenerate metadata. Admin and per-document legacy endpoints still have their separately documented synchronous behavior.
- **Recluster differs from reclassification**: it embeds summaries locally, clusters all eligible documents, then uses one LLM naming call per cluster before applying a new taxonomy.
- **`unclassified` vs `other`**: the LLM prompt no longer outputs `"other"` — it outputs `"unclassified"`. Old documents may still have `"other"`; all batch jobs and stats queries treat them identically.
- **Legacy vision can replace legacy analysis**: the automatic per-document pipeline still uses `VISION_FULL_PROMPT` and `_apply_analysis_result`; the new `index_documents` task and OCR Lab use metadata-only prompts and preserve classification.
- **AI image requests use up to three PDF pages**: `load_document_pages()` stacks pages 1–3 into one JPEG. Local/native PDF extraction still covers all pages. The plan/cost preview exposes the three-page cap.
- **Sync is now hard-delete**: `/api/admin/sync` `db.delete()`s missing/phantom docs (the old `is_deleted` soft-delete is migrated away — sync also purges any leftover `is_deleted=True` rows). It refuses to run (HTTP 503) if `check_library_accessible()` fails, so an unmounted NAS can't empty the library.
- **User-initiated document delete is also hard-delete**: `DELETE /api/documents/{id}` removes the file on disk, `thumbnail_path`, the ChromaDB vector (`services/embeddings.py::delete_document`), and the row — not just `is_deleted=true`. Sync's own hard-delete path (missing/phantom files) does **not** clean up the embedding, so a doc removed by deleting its file outside the app (then swept by sync) can leave an orphan vector in Chroma; not an issue for the in-app Delete button.
- **Log levels**: every `IndexingLog` row has `level` (`trace|debug|info|warning|error`). The `_log()` helpers default to `info`; pass `level=` to override. The Admin Log tab filters by minimum severity client-side.
- **ChromaDB `get(..., include=["embeddings"])` returns a numpy array**, not a plain list. Never test it with `x or default` or bare `if x:` — `bool(numpy_array)` raises `ValueError: The truth value of an array with more than one element is ambiguous` for anything but a single scalar. Check `is None` instead (see `services/embeddings.py::get_vectors` and `tests/test_embeddings.py`). This is easy to reintroduce because it only fails once the collection actually has 2+ matching embeddings — a code path that looks fine against an empty dev collection.
- **`python run.py` reload lag**: the backend dev server runs `uvicorn --reload` (`WatchFiles`), which takes a few seconds to kill the old worker and start a new one after any edit under `backend/`. If you trigger something through the live API (curl, a task run) right after editing, check the reload finished — look for `Started server process [pid]` after the matching `WatchFiles detected changes` line — before trusting the result; otherwise you're silently hitting the pre-edit code with no error to indicate it.
- **`.claude/launch.json`'s `"frontend"` entry runs `npm run dev` from the repo root**, not `frontend/`. Root `npm run dev` is the `concurrently` orchestrator that launches backend + frontend + compute together (see `package.json`) — starting it while a dedicated `backend` preview is already running on port 8000 collides and can leave orphaned worker processes that don't show up under their expected PID. For an isolated frontend-only preview use the `"frontend-preview"` entry (port 3001, correct `cwd`) instead.
