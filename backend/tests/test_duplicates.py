"""Pins duplicate-detection scoring and the find_duplicates task runner.

Doc: docs/duplicates.md and docs/code-map.md (services/duplicates.py,
services/task_runners.py: _find_duplicates).
Rule: combined_score averages whichever of image_score/text_score are
available for a pair; pairs below MIN_STORED_SCORE are never persisted; the
task is incremental by default (only documents without image_phash are
hashed and only pairs touching them are (re)scored) and force=True wipes
and recomputes everything.
"""
import asyncio

import pytest
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Document, DocumentDuplicate
from app.services import duplicates as dup
from app.services import task_runners as tasks_module


@pytest.fixture
def db_session(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    monkeypatch.setattr(tasks_module, "SessionLocal", TestSessionLocal)
    yield TestSessionLocal


def _add_doc(SessionLocal, **kwargs) -> int:
    db = SessionLocal()
    defaults = {
        "filename": kwargs.get("filename", "doc.pdf"),
        "filepath": f"/lib/{kwargs.get('filename', 'doc.pdf')}-{id(kwargs)}",
    }
    defaults.update(kwargs)
    doc = Document(**defaults)
    db.add(doc)
    db.commit()
    db.refresh(doc)
    doc_id = doc.id
    db.close()
    return doc_id


def _make_thumbnail(tmp_path, name: str, color: tuple[int, int, int]) -> str:
    path = tmp_path / name
    Image.new("RGB", (64, 64), color).save(path, "JPEG")
    return str(path)


# ── Scoring formulas ─────────────────────────────────────────────────────────

def test_image_score_identical_hashes_is_100():
    h = "8f8f8f8f8f8f8f8f"
    assert dup.image_score(h, h) == 100.0


def test_image_score_reflects_hamming_distance():
    # One bit flipped out of 64 → similarity just under 100%.
    a = "0000000000000000"
    b = "1000000000000000"  # top nibble differs by one bit (0x0 vs 0x1)
    score = dup.image_score(a, b)
    assert 98.0 < score < 100.0


def test_combine_scores_takes_the_stronger_available_signal():
    # Not an average: a weak text score must not drag down a strong image match
    # (or vice versa) — see the module docstring for the real-data rationale.
    assert dup.combine_scores(100.0, 50.0) == 100.0
    assert dup.combine_scores(80.0, None) == 80.0
    assert dup.combine_scores(None, 60.0) == 60.0
    assert dup.combine_scores(None, None) == 0.0


# ── backfill_missing_hashes ──────────────────────────────────────────────────

def test_backfill_missing_hashes_only_touches_docs_without_a_hash(db_session, tmp_path):
    thumb = _make_thumbnail(tmp_path, "a.jpg", (200, 50, 50))
    fresh_id = _add_doc(db_session, filename="fresh.pdf", thumbnail_path=thumb)
    already_id = _add_doc(db_session, filename="already.pdf", thumbnail_path=thumb, image_phash="abc123")
    no_thumb_id = _add_doc(db_session, filename="no_thumb.pdf", thumbnail_path=None)

    db = db_session()
    updated = dup.backfill_missing_hashes(db)
    fresh = db.query(Document).filter(Document.id == fresh_id).first()
    already = db.query(Document).filter(Document.id == already_id).first()
    no_thumb = db.query(Document).filter(Document.id == no_thumb_id).first()
    db.close()

    assert updated == [fresh_id]
    assert fresh.image_phash  # now hashed
    assert already.image_phash == "abc123"  # untouched, not re-hashed
    assert no_thumb.image_phash is None  # no file to hash


def test_backfill_missing_hashes_with_explicit_ids_rehashes_even_if_present(db_session, tmp_path):
    thumb = _make_thumbnail(tmp_path, "a.jpg", (10, 10, 10))
    doc_id = _add_doc(db_session, filename="a.pdf", thumbnail_path=thumb, image_phash="stale")

    db = db_session()
    updated = dup.backfill_missing_hashes(db, doc_ids=[doc_id])
    doc = db.query(Document).filter(Document.id == doc_id).first()
    db.close()

    assert updated == [doc_id]
    assert doc.image_phash != "stale"


# ── compute_new_pairs ─────────────────────────────────────────────────────────

def test_compute_new_pairs_stores_only_pairs_above_threshold(db_session, monkeypatch):
    monkeypatch.setattr("app.services.embeddings.get_vectors", lambda ids: {})

    same_hash = "ffffffffffffffff"
    other_hash = "0000000000000000"  # maximally different — well under threshold
    new_id = _add_doc(db_session, filename="new.pdf", image_phash=same_hash)
    match_id = _add_doc(db_session, filename="match.pdf", image_phash=same_hash)
    different_id = _add_doc(db_session, filename="different.pdf", image_phash=other_hash)

    db = db_session()
    stored = dup.compute_new_pairs(db, [new_id])
    rows = db.query(DocumentDuplicate).all()
    db.close()

    assert stored == 1
    assert len(rows) == 1
    row = rows[0]
    assert {row.doc_id_a, row.doc_id_b} == {new_id, match_id}
    assert row.combined_score == 100.0
    assert different_id not in (row.doc_id_a, row.doc_id_b)


def test_compute_new_pairs_keeps_strong_image_match_despite_weak_text_score(db_session, monkeypatch):
    # Regression: a real duplicate (same document, two file types) measured
    # image_score=97 but text_score=38 — averaging would have dropped it
    # below the noise floor of unrelated documents. max() must not.
    h = "ba437a7a786ac186"
    id_a = _add_doc(db_session, filename="payslip.jpg", image_phash=h)
    id_b = _add_doc(db_session, filename="payslip.pdf", image_phash=h)
    vectors = {id_a: [1.0, 0.0], id_b: [0.38, (1 - 0.38 ** 2) ** 0.5]}  # cosine sim ~= 0.38
    monkeypatch.setattr("app.services.embeddings.get_vectors", lambda ids: vectors)

    db = db_session()
    dup.compute_new_pairs(db, [id_a])
    row = db.query(DocumentDuplicate).first()
    db.close()

    assert row is not None
    assert row.text_score is not None and row.text_score < 50
    assert row.combined_score == 100.0  # driven by the image match, not the average


def test_compute_new_pairs_is_idempotent_and_updates_existing_row(db_session, monkeypatch):
    monkeypatch.setattr("app.services.embeddings.get_vectors", lambda ids: {})
    h = "1234567812345678"
    id_a = _add_doc(db_session, filename="a.pdf", image_phash=h)
    id_b = _add_doc(db_session, filename="b.pdf", image_phash=h)

    db = db_session()
    dup.compute_new_pairs(db, [id_a])
    dup.compute_new_pairs(db, [id_a])  # re-run should update, not duplicate
    rows = db.query(DocumentDuplicate).all()
    db.close()

    assert len(rows) == 1


def test_compute_new_pairs_uses_text_score_when_no_image_hash(db_session, monkeypatch):
    id_a = _add_doc(db_session, filename="a.pdf")
    id_b = _add_doc(db_session, filename="b.pdf")
    vectors = {id_a: [1.0, 0.0], id_b: [1.0, 0.0]}
    monkeypatch.setattr("app.services.embeddings.get_vectors", lambda ids: vectors)

    db = db_session()
    stored = dup.compute_new_pairs(db, [id_a])
    row = db.query(DocumentDuplicate).first()
    db.close()

    assert stored == 1
    assert row.image_score is None
    assert row.text_score == 100.0
    assert row.combined_score == 100.0


# ── _find_duplicates task runner ─────────────────────────────────────────────

def test_find_duplicates_task_hashes_new_docs_and_stores_pairs(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr("app.services.embeddings.get_vectors", lambda ids: {})
    monkeypatch.setattr(tasks_module, "_log", lambda *a, **k: None)
    monkeypatch.setattr(tasks_module, "_set_progress", lambda *a, **k: None)
    monkeypatch.setattr(tasks_module, "_is_stopped", lambda task_id: False)
    finishes = []
    monkeypatch.setattr(tasks_module, "_finish", lambda *a, **k: finishes.append((a, k)))

    thumb_a = _make_thumbnail(tmp_path, "a.jpg", (5, 5, 5))
    thumb_b = _make_thumbnail(tmp_path, "b.jpg", (5, 5, 5))  # identical color → identical pHash
    _add_doc(db_session, filename="a.pdf", thumbnail_path=thumb_a)
    _add_doc(db_session, filename="b.pdf", thumbnail_path=thumb_b)

    asyncio.run(tasks_module._find_duplicates(123, {}))

    db = db_session()
    docs = db.query(Document).all()
    pairs = db.query(DocumentDuplicate).all()
    db.close()

    assert all(d.image_phash for d in docs)
    assert len(pairs) == 1
    assert pairs[0].combined_score == 100.0
    assert finishes and finishes[0][0][1] == "done"


def test_find_duplicates_incremental_run_does_not_rehash_existing_docs(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr("app.services.embeddings.get_vectors", lambda ids: {})
    monkeypatch.setattr(tasks_module, "_log", lambda *a, **k: None)
    monkeypatch.setattr(tasks_module, "_set_progress", lambda *a, **k: None)
    monkeypatch.setattr(tasks_module, "_is_stopped", lambda task_id: False)
    monkeypatch.setattr(tasks_module, "_finish", lambda *a, **k: None)

    thumb = _make_thumbnail(tmp_path, "a.jpg", (1, 2, 3))
    doc_id = _add_doc(db_session, filename="a.pdf", thumbnail_path=thumb, image_phash="untouched")

    asyncio.run(tasks_module._find_duplicates(123, {}))

    db = db_session()
    doc = db.query(Document).filter(Document.id == doc_id).first()
    db.close()

    assert doc.image_phash == "untouched"  # incremental run skips already-hashed docs


def test_find_duplicates_force_rehashes_and_clears_existing_pairs(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr("app.services.embeddings.get_vectors", lambda ids: {})
    monkeypatch.setattr(tasks_module, "_log", lambda *a, **k: None)
    monkeypatch.setattr(tasks_module, "_set_progress", lambda *a, **k: None)
    monkeypatch.setattr(tasks_module, "_is_stopped", lambda task_id: False)
    monkeypatch.setattr(tasks_module, "_finish", lambda *a, **k: None)

    thumb = _make_thumbnail(tmp_path, "a.jpg", (9, 9, 9))
    id_a = _add_doc(db_session, filename="a.pdf", thumbnail_path=thumb, image_phash="stale-a")
    id_b = _add_doc(db_session, filename="b.pdf", thumbnail_path=thumb, image_phash="stale-b")

    db = db_session()
    db.add(DocumentDuplicate(doc_id_a=id_a, doc_id_b=id_b, image_score=1.0, text_score=None, combined_score=1.0))
    db.commit()
    db.close()

    asyncio.run(tasks_module._find_duplicates(123, {"force": True}))

    db = db_session()
    docs = {d.id: d for d in db.query(Document).all()}
    pairs = db.query(DocumentDuplicate).all()
    db.close()

    assert docs[id_a].image_phash not in ("stale-a", None)
    assert docs[id_b].image_phash not in ("stale-b", None)
    assert len(pairs) == 1
    assert pairs[0].combined_score == 100.0  # re-scored from the identical-color thumbnails, not the stale 1.0
