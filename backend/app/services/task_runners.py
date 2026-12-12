"""Background task runners + dispatcher for the Tasks panel.

Split out of routers/tasks.py to keep that router focused on CRUD/control
endpoints. This module owns `_run_task_bg` (the type→runner dispatcher),
`recover_running_tasks` (startup recovery of orphaned "running" rows), and
the short in-process runners. Long batch runners live in their own modules
(batch_ocr_mistral.py / batch_ocr_gemini.py / batch_analysis.py).
"""
import asyncio
from datetime import datetime

from sqlalchemy import exists, func, select

from ..database import SessionLocal
from ..models import Document, DocumentDuplicate, Task

from .task_runtime import (
    capture_finishes,
    finish as _finish,
    is_stopped as _is_stopped,
    log_task as _log,
    set_progress as _set_progress,
)
from .batch_ocr_mistral import run_batch_ocr_mistral
from .batch_ocr_gemini import run_batch_ocr_gemini
from .batch_analysis import run_batch_analysis_gemini
from .image_compress import run_compress_images

# Task types that submit a remote batch job and can reconnect to it via
# batch_job_id (saved in Task.result_summary) instead of resubmitting.
BATCH_RESUMABLE_TYPES = (
    "batch_ocr_mistral", "batch_ocr_gemini", "batch_analysis_gemini",
    "reclassify_unclassified", "reclassify_all", "index_documents",
)


def _has_single_char_tag():
    tag_items = func.json_each(Document.tags).table_valued("value").alias("tag_items")
    return exists(
        select(1)
        .select_from(tag_items)
        .where(func.length(tag_items.c.value) == 1)
    )


async def _run_task_bg(task_id: int, task_type: str, config: dict) -> None:
    import logging
    logger = logging.getLogger(__name__)
    try:
        if task_type == "index_documents":
            await _index_documents(task_id, config)
        elif task_type == "index_unindexed":
            await _index_unindexed(task_id, config)
        elif task_type == "sync_library":
            await _sync_library(task_id, config)
        elif task_type == "reclassify_unclassified":
            await _reclassify_unclassified(task_id, config)
        elif task_type == "reclassify_all":
            await _reclassify_all(task_id, config)
        elif task_type == "recluster":
            await _recluster(task_id, config)
        elif task_type == "embed_missing":
            await _embed_missing(task_id, config)
        elif task_type == "fix_quality":
            await _fix_quality(task_id, config)
        elif task_type == "batch_ocr_mistral":
            await run_batch_ocr_mistral(task_id, config)
        elif task_type == "batch_ocr_gemini":
            await run_batch_ocr_gemini(task_id, config)
        elif task_type == "batch_analysis_gemini":
            await run_batch_analysis_gemini(task_id, config)
        elif task_type == "cleanup_missing":
            await _cleanup_missing(task_id, config)
        elif task_type == "compress_images":
            await run_compress_images(task_id, config)
        elif task_type == "find_duplicates":
            await _find_duplicates(task_id, config)
        else:
            _log(task_id, f"Unknown task type: {task_type}", "error")
            _finish(task_id, "error")
    except Exception as exc:
        logger.exception("Task %s (%s) failed", task_id, task_type)
        _log(task_id, f"Error: {exc}", "error")
        _finish(task_id, "error")


async def recover_running_tasks() -> None:
    """Recover Task rows stuck at status="running" after an unclean restart.

    Background runners execute as in-process asyncio coroutines (FastAPI
    BackgroundTasks) with no separate worker process — a pod restart kills
    them mid-flight without ever updating the Task row, so it stays at
    status="running" forever, which also blocks both the Run and Resume
    buttons in the UI. Called once at app startup (see main.py).

    Batch tasks that already had a remote job submitted (`batch_job_id` saved
    in result_summary) are auto-resumed — the remote job survives the
    restart, since it runs on the provider's servers, not in this process.
    Everything else is reset to "stopped" so the user can manually re-run it;
    any work already committed to the DB before the restart is preserved.
    """
    db = SessionLocal()
    try:
        orphaned = db.query(Task).filter(Task.status == "running").all()
        to_resume: list[tuple[int, str, dict]] = []
        to_note: list[int] = []
        for task in orphaned:
            batch_job_id = (task.result_summary or {}).get("batch_job_id")
            if task.task_type in BATCH_RESUMABLE_TYPES and batch_job_id:
                task.started_at = datetime.utcnow()
                task.finished_at = None
                to_resume.append((
                    task.id, task.task_type,
                    {**(task.config or {}), "resume_batch_job_id": str(batch_job_id)},
                ))
            else:
                task.status = "stopped"
                task.finished_at = datetime.utcnow()
                to_note.append(task.id)
        db.commit()
    finally:
        db.close()

    for task_id in to_note:
        _log(task_id, "⚠️ Backend restarted while this task was running — marked as stopped.", "warning")

    for task_id, task_type, config in to_resume:
        _log(task_id, "🔄 Backend restarted — auto-resuming, reconnecting to the remote batch job.")
        asyncio.create_task(_run_task_bg(task_id, task_type, config))


async def _index_unindexed(task_id: int, config: dict) -> None:
    from .indexer import index_document

    limit = int(config.get("limit", 50))
    _log(task_id, f"Starting: index up to {limit} unindexed documents")

    db = SessionLocal()
    try:
        docs = (
            db.query(Document)
            .filter(Document.ocr_status == "pending", Document.is_deleted == False)
            .limit(limit)
            .all()
        )
        total = len(docs)
        _log(task_id, f"Found {total} pending document(s)")
        _set_progress(task_id, 0, total)

        for i, doc in enumerate(docs):
            if _is_stopped(task_id):
                _log(task_id, f"Stopped after {i} document(s)")
                return
            try:
                await index_document(doc.id)
                db.refresh(doc)
                doc_type = doc.document_type or "unclassified"
                tags_str = ", ".join((doc.tags or [])[:5])
                suffix = f" [{tags_str}]" if tags_str else ""
                _log(task_id, f"✓ {doc.filename} → {doc_type}{suffix}")
            except Exception as exc:
                _log(task_id, f"✗ {doc.filename}: {exc}", "error")
            _set_progress(task_id, i + 1, total)
    finally:
        db.close()

    _finish(task_id, "done", {"processed": total})
    _log(task_id, f"Done — {total} document(s) processed")


def _persist_pipeline_config(task_id: int, config: dict, stage: str) -> dict:
    updated = {**config, "pipeline_stage": stage}
    db = SessionLocal()
    try:
        task = db.query(Task).filter(Task.id == task_id).first()
        if task:
            previous_stage = (task.config or {}).get("pipeline_stage")
            task.config = updated
            if previous_stage != stage:
                task.result_summary = {"phase": "preparing", "pipeline_stage": stage}
            db.commit()
    finally:
        db.close()
    return updated


async def _captured_stage(task_id: int, runner, config: dict) -> bool:
    with capture_finishes() as outcomes:
        await runner(task_id, config)
    if _is_stopped(task_id):
        return False
    if not outcomes:
        _log(task_id, "Pipeline stage ended without a completion result", "error")
        _finish(task_id, "error")
        return False
    status, result = outcomes[-1]
    if status != "done":
        _finish(task_id, status, result)
        return False
    return True


async def _extract_local_text(task_id: int, doc_ids: list[int]) -> bool:
    from .indexer import _is_docx, _is_txt, _run_docx_extract, _run_txt_extract, _run_ocr
    db = SessionLocal()
    try:
        docs = db.query(Document).filter(Document.id.in_(doc_ids)).all()
        _log(task_id, f"Local text extraction: {len(docs)} document(s)")
        for index, doc in enumerate(docs):
            if _is_stopped(task_id):
                return False
            if (doc.ocr_text or "").strip():
                continue
            if _is_docx(doc):
                await _run_docx_extract(doc, db)
            elif _is_txt(doc):
                await _run_txt_extract(doc, db)
            else:
                await _run_ocr(doc, db)
            _set_progress(task_id, index + 1, len(docs))
        return True
    finally:
        db.close()


def _reset_blank_photos(doc_ids: list[int]) -> list[int]:
    """Clear the OCR text of images with no readable text and return their ids.

    Mistral/local OCR leaves a photo with an empty or placeholder text (or an earlier run
    stored a raw model reply), so text-only analysis would only say "no text". With the text
    cleared, the Gemini batch routes the image through vision instead, which returns a
    description, tags and summary.
    """
    from .indexing_plan import is_blank_photo

    db = SessionLocal()
    try:
        photos = [d for d in db.query(Document).filter(Document.id.in_(doc_ids)).all() if is_blank_photo(d)]
        for doc in photos:
            doc.ocr_text = None
            doc.ocr_status = "pending"
        db.commit()
        return [d.id for d in photos]
    finally:
        db.close()


async def _describe_photos(
    task_id: int, config: dict, doc_ids: list[int], common: dict,
    gemini_provider_id, stage: str | None, resume_job_id,
) -> bool:
    """Send images with no readable text (photos) to Gemini vision for a visual description."""
    photo_ids = _reset_blank_photos(doc_ids)
    if not photo_ids:
        return True

    _log(task_id, f"📷 {len(photo_ids)} image(s) without readable text → Gemini vision description")
    _persist_pipeline_config(task_id, config, "gemini_photos")
    runner_config = {
        **common, "provider_id": gemini_provider_id, "doc_ids": photo_ids,
        "metadata_only": True,
    }
    if stage == "gemini_photos" and resume_job_id:
        runner_config["resume_batch_job_id"] = resume_job_id
    return await _captured_stage(task_id, run_batch_ocr_gemini, runner_config)


async def _index_documents(task_id: int, config: dict) -> None:
    """Lazy pipeline: reuse text, fill metadata, and leave classification unchanged."""
    from .indexing_plan import build_index_plan

    strategy = config.get("strategy", "mistral_gemini")
    limit = int(config.get("limit", 500))
    gemini_provider_id = config.get("gemini_provider_id")
    mistral_provider_id = config.get("mistral_provider_id")
    resume_job_id = config.get("resume_batch_job_id")
    db = SessionLocal()
    try:
        plan = build_index_plan(
            db, strategy, limit,
            int(gemini_provider_id) if gemini_provider_id else None,
        )
    finally:
        db.close()
    doc_ids = list(config.get("document_ids") or plan["document_ids"])
    if not doc_ids:
        _log(task_id, "All documents already have analysis; nothing to do")
        _finish(task_id, "done", {"processed": 0, "plan": plan})
        return

    config = {**config, "document_ids": doc_ids}
    _log(task_id, (
        f"Lazy plan: {plan['total_candidates']} candidate(s), "
        f"{plan['already_has_text']} already have text, {plan['native_text']} native-text, "
        f"{plan['needs_visual_ocr']} need OCR; estimated cost ${plan['estimated_cost_usd']:.4f}"
    ))
    stage = config.get("pipeline_stage")
    common = {"limit": limit, "poll_interval": int(config.get("poll_interval", 30))}

    if strategy == "gemini_complete":
        _reset_blank_photos(doc_ids)  # earlier placeholder/raw-reply "text" must not hide a photo from vision
        config = _persist_pipeline_config(task_id, config, "gemini_complete")
        runner_config = {
            **common, "provider_id": gemini_provider_id, "doc_ids": doc_ids,
            "metadata_only": True,
        }
        if stage == "gemini_complete" and resume_job_id:
            runner_config["resume_batch_job_id"] = resume_job_id
        if not await _captured_stage(task_id, run_batch_ocr_gemini, runner_config):
            return
    else:
        if strategy == "mistral_gemini" and stage not in ("gemini_photos", "gemini_analysis"):
            native_ids = list(plan["native_text_ids"])
            visual_ids = list(plan["visual_ocr_ids"])
            if native_ids and not await _extract_local_text(task_id, native_ids):
                return
            if visual_ids:
                config = _persist_pipeline_config(task_id, config, "mistral_ocr")
                runner_config = {
                    **common, "provider_id": mistral_provider_id, "doc_ids": visual_ids,
                }
                if stage == "mistral_ocr" and resume_job_id:
                    runner_config["resume_batch_job_id"] = resume_job_id
                if not await _captured_stage(task_id, run_batch_ocr_mistral, runner_config):
                    return
        elif strategy == "local_gemini" and stage not in ("gemini_photos", "gemini_analysis"):
            if not await _extract_local_text(
                task_id, list(plan["native_text_ids"] + plan["visual_ocr_ids"])
            ):
                return

        if stage != "gemini_analysis" and not await _describe_photos(
            task_id, config, doc_ids, common, gemini_provider_id, stage, resume_job_id,
        ):
            return

        config = _persist_pipeline_config(task_id, config, "gemini_analysis")
        analysis_config = {
            **common, "provider_id": gemini_provider_id, "doc_ids": doc_ids,
            "metadata_only": True,
        }
        if stage == "gemini_analysis" and resume_job_id:
            analysis_config["resume_batch_job_id"] = resume_job_id
        if not await _captured_stage(task_id, run_batch_analysis_gemini, analysis_config):
            return

    _finish(task_id, "done", {"processed": len(doc_ids), "plan": plan})
    _log(task_id, f"Indexing complete: {len(doc_ids)} document(s); classification unchanged")


async def _sync_library(task_id: int, config: dict) -> None:
    from .indexer import index_document
    from .storage import compute_file_hash, guess_mime, scan_library_for_new_files
    from .thumbnails import generate_thumbnail

    _log(task_id, "Scanning library for new files…")

    db = SessionLocal()
    try:
        known = {
            d.filepath
            for d in db.query(Document.filepath).filter(Document.is_deleted == False)
        }
        new_paths = scan_library_for_new_files(known)
        _log(task_id, f"Found {len(new_paths)} new file(s)")
        _set_progress(task_id, 0, len(new_paths))

        added = 0
        for i, p in enumerate(new_paths):
            if _is_stopped(task_id):
                _log(task_id, f"Stopped — added {added} file(s)")
                return
            try:
                file_hash = compute_file_hash(p)
                if db.query(Document).filter(Document.file_hash == file_hash).first():
                    continue
                mime = guess_mime(p)
                doc = Document(
                    filename=p.name, filepath=str(p),
                    file_hash=file_hash, file_size=p.stat().st_size, mime_type=mime,
                )
                db.add(doc)
                db.flush()
                thumb = generate_thumbnail(str(p), doc.id)
                if thumb:
                    doc.thumbnail_path = thumb
                db.commit()
                await index_document(doc.id)
                added += 1
                _log(task_id, f"✓ Added: {p.name}")
            except Exception as exc:
                _log(task_id, f"✗ {p.name}: {exc}", "error")
            _set_progress(task_id, i + 1, len(new_paths))
    finally:
        db.close()

    _finish(task_id, "done", {"found": len(new_paths), "added": added})
    _log(task_id, f"Done — {added} new document(s) added")


async def _reclassify_unclassified(task_id: int, config: dict) -> None:
    await run_batch_analysis_gemini(task_id, {
        **config, "doc_scope": "classification_unclassified", "classification_only": True,
    })


async def _reclassify_all(task_id: int, config: dict) -> None:
    await run_batch_analysis_gemini(task_id, {
        **config, "doc_scope": "classification_all", "classification_only": True,
    })


async def _recluster(task_id: int, config: dict) -> None:
    from .recluster import run_recluster

    max_clusters = int(config.get("max_clusters", 40))
    min_clusters = int(config.get("min_clusters", 2))
    provider_id = config.get("provider_id")
    provider_id = int(provider_id) if provider_id else None
    _log(task_id, f"Starting: cluster-based recategorization (min_clusters={min_clusters}, max_clusters={max_clusters})")
    result = await run_recluster(task_id=task_id, max_clusters=max_clusters, min_clusters=min_clusters, provider_id=provider_id)
    _finish(task_id, "done", result)
    _log(task_id, f"Done — {result.get('applied', 0)} documents in {result.get('clusters', 0)} clusters")


async def _embed_missing(task_id: int, config: dict) -> None:
    """Embed every analyzed document (summary present) that has no embedding yet.

    Scans the whole archive — not just freshly-added docs — so it backfills the
    vector index after it was reset or for documents analyzed before embeddings
    existed. Logs the candidate count up front.

    config.force=True re-embeds ALL analyzed documents, ignoring existing vectors.
    """
    from .indexer import _run_embedding
    from .embeddings import embedded_ids

    force = bool(config.get("force", False))
    _log(task_id, "Starting: " + ("force-recomputing all embeddings" if force else "embedding documents that are missing embeddings"))

    db = SessionLocal()
    try:
        from sqlalchemy import and_, or_
        existing = embedded_ids()
        # Mirror the criterion from _run_embedding in services/indexer.py:
        # a document can be embedded if it has a summary OR ocr_text.
        embeddable = (
            db.query(Document)
            .filter(
                Document.is_deleted == False,
                or_(
                    and_(Document.summary.isnot(None), Document.summary != ""),
                    and_(Document.ocr_text.isnot(None), Document.ocr_text != ""),
                ),
            )
            .all()
        )
        if force:
            missing = embeddable
            _log(task_id,
                 f"Force mode: re-embedding all {len(missing)} embeddable document(s) "
                 f"({len(existing)} already had embeddings)")
        else:
            missing = [d for d in embeddable if d.id not in existing]
            _log(task_id,
                 f"Candidates: {len(missing)} document(s) missing embeddings "
                 f"({len(embeddable)} embeddable total, {len(existing)} already embedded)")
        total = len(missing)
        _set_progress(task_id, 0, total)

        processed = errors = 0
        for i, doc in enumerate(missing):
            if _is_stopped(task_id):
                _log(task_id, f"Stopped after {i} document(s)")
                return
            try:
                await _run_embedding(doc, db)
                db.commit()
                processed += 1
                _log(task_id, f"✓ {doc.filename}")
            except Exception as exc:
                errors += 1
                _log(task_id, f"✗ {doc.filename}: {exc}", "error")
            _set_progress(task_id, i + 1, total)
    finally:
        db.close()

    _finish(task_id, "done", {"processed": processed, "errors": errors, "candidates": total})
    _log(task_id, f"Done — embedded {processed} document(s), {errors} error(s)")


async def _fix_quality(task_id: int, config: dict) -> None:
    """Process documents that have a specific quality gap.

    Analysis gaps (no_analysis/no_summary/no_tags/single_char_tag/no_category)
    are sent to Gemini Batch via run_batch_ocr_gemini with an explicit doc_ids
    list — its per-document hybrid routing (_needs_vision) sends the image for
    documents with no OCR/vision text yet (one request does recognition +
    analysis + tags together) and stays text-only for documents that already
    have text, matching the previous run_batch_analysis_gemini behavior for
    that case. OCR and embedding gaps are handled sequentially as before.
    """
    from .indexer import index_document, embed_document_by_id
    from sqlalchemy import or_, String

    quality = config.get("quality_filter", "")
    _log(task_id, f"Starting: fix quality gap '{quality}'")

    db = SessionLocal()
    try:
        base = db.query(Document).filter(Document.is_deleted == False)

        if quality == "no_ocr":
            docs = base.filter(
                or_(Document.ocr_status != "done", Document.ocr_text == None, Document.ocr_text == "")
            ).all()
            operation = "ocr"
        elif quality == "no_embedding":
            from .embeddings import embedded_ids
            emb_ids = embedded_ids()
            docs = [d for d in base.all() if d.id not in emb_ids]
            operation = "embedding"
        elif quality == "no_analysis":
            docs = base.filter(Document.analysis_status != "done").all()
            operation = "batch_analysis"
        elif quality == "no_summary":
            docs = base.filter(or_(Document.summary == None, Document.summary == "")).all()
            operation = "batch_analysis"
        elif quality == "no_tags":
            docs = base.filter(or_(Document.tags == None, Document.tags.cast(String) == "[]")).all()
            operation = "batch_analysis"
        elif quality == "single_char_tag":
            docs = base.filter(_has_single_char_tag()).all()
            operation = "batch_analysis"
        elif quality == "no_category":
            docs = base.filter(
                or_(
                    Document.document_type == None,
                    Document.document_type == "other",
                )
            ).all()
            operation = "batch_analysis"
        else:
            _log(task_id, f"Unknown quality_filter: {quality!r}", "error")
            _finish(task_id, "error")
            return

        total = len(docs)
        _log(task_id, f"Found {total} document(s) with gap: {quality!r}")
        _set_progress(task_id, 0, total)
        doc_ids = [d.id for d in docs]
        doc_names = {d.id: d.filename for d in docs}
    finally:
        db.close()

    if operation == "batch_analysis":
        if not doc_ids:
            _log(task_id, "No documents to process")
            _finish(task_id, "done", {"processed": 0})
            return
        _log(task_id, f"Delegating {len(doc_ids)} document(s) to Gemini Batch OCR+Analysis…")
        await run_batch_ocr_gemini(task_id, {**config, "doc_ids": doc_ids})
        return

    processed = errors = 0
    for i, doc_id in enumerate(doc_ids):
        if _is_stopped(task_id):
            _log(task_id, f"Stopped after {i} document(s)")
            return
        fname = doc_names.get(doc_id, str(doc_id))
        try:
            if operation == "ocr":
                await index_document(doc_id, True)
            else:
                await embed_document_by_id(doc_id)
            processed += 1
            _log(task_id, f"✓ {fname}")
        except Exception as exc:
            errors += 1
            _log(task_id, f"✗ {fname}: {exc}", "error")
        _set_progress(task_id, i + 1, total)

    _finish(task_id, "done", {"processed": processed, "errors": errors})
    _log(task_id, f"Done — {processed} document(s) processed, {errors} error(s)")


async def _find_duplicates(task_id: int, config: dict) -> None:
    """Detect near-duplicate documents by first-page image + text similarity.

    Incremental by default: only documents without a stored image_phash are
    hashed, then scored against every other document (see services/duplicates.py
    for the scoring formula). config.force=True re-hashes and re-scores
    everything from scratch.
    """
    from .duplicates import backfill_missing_hashes, compute_new_pairs

    force = bool(config.get("force", False))
    _log(task_id, "Starting: " + ("force re-scanning all documents" if force else "scanning for new/changed documents"))

    db = SessionLocal()
    try:
        if force:
            db.query(Document).filter(Document.is_deleted == False).update({"image_phash": None})
            db.query(DocumentDuplicate).delete()
            db.commit()

        new_ids = backfill_missing_hashes(db)
        total = len(new_ids)
        _log(task_id, f"Hashed {total} document(s) needing a perceptual hash")
        _set_progress(task_id, 0, max(total, 1))

        if _is_stopped(task_id):
            _log(task_id, "Stopped before scoring pairs")
            return

        stored = compute_new_pairs(db, new_ids)
        _set_progress(task_id, max(total, 1), max(total, 1))
    finally:
        db.close()

    _finish(task_id, "done", {"hashed": total, "pairs_stored": stored})
    _log(task_id, f"Done — hashed {total} document(s), stored {stored} candidate pair(s)")


async def _cleanup_missing(task_id: int, config: dict) -> None:
    """Soft-delete DB entries whose files no longer exist on disk."""
    from pathlib import Path

    _log(task_id, "Scanning for missing files…")

    db = SessionLocal()
    try:
        docs = db.query(Document).filter(Document.is_deleted == False).all()
        total = len(docs)
        _set_progress(task_id, 0, total)
        _log(task_id, f"Checking {total} document(s)")

        removed = 0
        for i, doc in enumerate(docs):
            if _is_stopped(task_id):
                _log(task_id, f"Stopped after checking {i} document(s)")
                return
            if not Path(doc.filepath).exists():
                doc.is_deleted = True
                db.commit()
                removed += 1
                _log(task_id, f"✗ Missing — removed from DB: {doc.filename}")
            _set_progress(task_id, i + 1, total)
    finally:
        db.close()

    _finish(task_id, "done", {"checked": total, "removed": removed})
    _log(task_id, f"Done — checked {total}, removed {removed} missing file(s)")
