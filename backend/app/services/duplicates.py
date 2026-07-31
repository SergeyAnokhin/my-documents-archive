"""Duplicate-document detection.

Two independent signals, first-page only (thumbnails are already first-page-only
for PDFs — see services/thumbnails.py — so no extra rendering is needed):

  image_score  — perceptual hash (pHash) of the thumbnail JPEG. Robust to
                 different scan resolution, quality, and re-compression, so a
                 document scanned twice at different settings still matches.
  text_score   — cosine similarity of the existing Chroma text embedding
                 (services/embeddings.py). Tolerant to small OCR-engine noise
                 between two recognitions of the same page.

combined_score is the *stronger* of whichever signal(s) are available for a
pair (only one, if the other side is missing — e.g. no OCR text yet), not an
average. Measured against a real library, the same document re-saved as a
different file type scored 97% on image but only 38% on text — sentence
embeddings capture topic similarity, not near-duplicate text, so they're a
much noisier signal for this than pHash. Averaging would have hidden the
clearest true duplicate below the noise floor of unrelated documents;
taking the max does not, since either signal alone is strong enough evidence
on its own (a visual match doesn't need corroborating text, and vice versa).

Results are cached in the document_duplicates table so the UI never
recomputes anything; the `find_duplicates` task (services/task_runners.py)
keeps it incrementally up to date: only documents without a stored
image_phash are (re)hashed, and only pairs involving those documents are
(re)scored.
"""
import logging
from pathlib import Path

import imagehash
from PIL import Image

from ..models import Document, DocumentDuplicate

log = logging.getLogger(__name__)


# pHash of a scanned document is dominated by the mostly-white page background,
# so unrelated documents routinely land 40-69% "similar" by image alone (measured
# against a real library). True duplicates/rescans land at 90-100% even under
# heavy JPEG re-compression, blur, or a few degrees of scan skew. 72 sits
# comfortably above that noise ceiling without rejecting real rescans.
MIN_STORED_SCORE = 72.0  # discard pairs scoring below this — keeps the table small and noise-free
HASH_BITS = 64            # imagehash.phash() default hash_size=8 → 8x8 = 64-bit hash


def compute_phash(thumbnail_path: str) -> str | None:
    """Return the perceptual hash of a thumbnail as a hex string, or None on failure."""
    try:
        with Image.open(thumbnail_path) as img:
            return str(imagehash.phash(img))
    except Exception as exc:
        log.warning("phash failed for %s: %s", thumbnail_path, exc)
        return None


def image_score(hash_a: str, hash_b: str) -> float:
    """Hamming-distance similarity between two pHash hex strings, 0-100."""
    dist = imagehash.hex_to_hash(hash_a) - imagehash.hex_to_hash(hash_b)
    return max(0.0, 100.0 * (1 - dist / HASH_BITS))


def text_score(vector_a, vector_b) -> float:
    """Cosine similarity between two (already-normalized) embedding vectors, 0-100."""
    import numpy as np
    sim = float(np.dot(vector_a, vector_b))
    return max(0.0, 100.0 * sim)


def combine_scores(image: float | None, text: float | None) -> float:
    scores = [s for s in (image, text) if s is not None]
    return round(max(scores), 1) if scores else 0.0


def _pair_key(id_a: int, id_b: int) -> tuple[int, int]:
    return (id_a, id_b) if id_a < id_b else (id_b, id_a)


def backfill_missing_hashes(db, doc_ids: list[int] | None = None) -> list[int]:
    """Compute image_phash for documents that don't have one yet.

    Pass doc_ids to (re)hash a specific set (used by force re-scans); omit it
    to hash only documents still missing a hash (the normal incremental path).
    Returns the ids that were successfully hashed.
    """
    q = db.query(Document).filter(Document.is_deleted == False, Document.thumbnail_path.isnot(None))
    q = q.filter(Document.id.in_(doc_ids)) if doc_ids is not None else q.filter(Document.image_phash.is_(None))

    updated = []
    for doc in q.all():
        if not doc.thumbnail_path or not Path(doc.thumbnail_path).exists():
            continue
        h = compute_phash(doc.thumbnail_path)
        if h:
            doc.image_phash = h
            updated.append(doc.id)
    db.commit()
    return updated


def compute_new_pairs(db, new_doc_ids: list[int]) -> int:
    """Score every (new, existing) and (new, new) document pair and upsert those
    scoring >= MIN_STORED_SCORE into document_duplicates. Returns pairs stored.
    """
    from .embeddings import get_vectors

    if not new_doc_ids:
        return 0

    all_docs = db.query(Document).filter(Document.is_deleted == False).all()
    by_id = {d.id: d for d in all_docs}
    new_set = set(new_doc_ids)
    other_ids = [d.id for d in all_docs if d.id not in new_set]

    vectors = get_vectors(list(by_id.keys()))

    pairs: set[tuple[int, int]] = set()
    for nid in new_doc_ids:
        for oid in other_ids:
            pairs.add(_pair_key(nid, oid))
    new_list = list(new_doc_ids)
    for i, a in enumerate(new_list):
        for b in new_list[i + 1:]:
            pairs.add(_pair_key(a, b))

    stored = 0
    for id_a, id_b in pairs:
        doc_a, doc_b = by_id.get(id_a), by_id.get(id_b)
        if not doc_a or not doc_b:
            continue

        img = (
            image_score(doc_a.image_phash, doc_b.image_phash)
            if doc_a.image_phash and doc_b.image_phash else None
        )
        txt = (
            text_score(vectors[id_a], vectors[id_b])
            if id_a in vectors and id_b in vectors else None
        )
        combined = combine_scores(img, txt)
        if combined < MIN_STORED_SCORE:
            continue

        existing = db.query(DocumentDuplicate).filter(
            DocumentDuplicate.doc_id_a == id_a, DocumentDuplicate.doc_id_b == id_b
        ).first()
        if existing:
            existing.image_score = img
            existing.text_score = txt
            existing.combined_score = combined
        else:
            db.add(DocumentDuplicate(
                doc_id_a=id_a, doc_id_b=id_b,
                image_score=img, text_score=txt, combined_score=combined,
            ))
        stored += 1

    db.commit()
    return stored
