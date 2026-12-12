"""Pins how photos (images with no readable text) and HEIC files are handled.

Doc:  docs/processing-map.md §Photos and HEIC
Rule: an image that OCR returned nothing readable for is described by Gemini vision
      instead of being analyzed as "(no text available)", and HEIC files open in Pillow.
"""
import asyncio

import pytest
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Document
from app.services import task_runners as tasks_module
from app.services.indexing_plan import is_blank_photo


def _doc(name, text):
    return Document(filename=name, filepath=f"/data/library/{name}", ocr_text=text, ocr_status="done")


@pytest.mark.parametrize("name,text,expected", [
    ("photo.jpg", None, True),
    ("photo.jpg", "", True),
    ("photo.heic", "[изображение]", True),                 # Mistral placeholder for a pure picture
    ("photo.png", "![img-0.jpeg](img-0.jpeg)", True),      # raw markdown image link
    ("photo.jpg", "[изображение]\n\n[изображение]  ", True),
    ("scan.jpg", "Facture n° 123 du 12/03/2021", False),   # real scan keeps its text
    ("scan.jpg", "[изображение] Facture", False),          # text next to a picture is still text
    ("doc.pdf", None, False),                              # only image files are photo candidates
    ("doc.docx", "", False),
])
def test_is_blank_photo(name, text, expected):
    assert is_blank_photo(_doc(name, text)) is expected


RAW_REPLY_NO_TEXT = '{\n  "text": "",\n  "summary": "An outdoor view of a brick house.",\n  "tags": ["house"]\n}'
RAW_REPLY_WITH_TEXT = '{"text": "Facture 2021", "summary": "An invoice", "tags": []}'


def test_raw_model_reply_stored_as_ocr_text_still_counts_as_blank():
    # An earlier run saved the whole Gemini JSON reply as OCR text for a photo; re-indexing must redo it.
    assert is_blank_photo(_doc("house.png", RAW_REPLY_NO_TEXT)) is True
    assert is_blank_photo(_doc("scan.png", RAW_REPLY_WITH_TEXT)) is False
    assert is_blank_photo(_doc("notes.png", '{"not": "a model reply"}')) is False


@pytest.fixture
def session_factory(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'photos.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    monkeypatch.setattr(tasks_module, "SessionLocal", factory)
    monkeypatch.setattr(tasks_module, "_log", lambda *a, **k: None)
    monkeypatch.setattr(tasks_module, "_persist_pipeline_config", lambda task_id, config, stage: {**config, "pipeline_stage": stage})
    return factory


def test_describe_photos_sends_only_blank_images_to_gemini_vision(session_factory, monkeypatch):
    with session_factory() as db:
        db.add_all([
            _doc("garden.heic", "[изображение]"),
            _doc("scan.jpg", "Contrat de bail 2020"),
            _doc("letter.pdf", None),
        ])
        db.commit()
        ids = {d.filename: d.id for d in db.query(Document).all()}

    captured = {}

    async def fake_stage(task_id, runner, config):
        captured["runner"] = runner
        captured["config"] = config
        return True

    monkeypatch.setattr(tasks_module, "_captured_stage", fake_stage)

    ok = asyncio.run(tasks_module._describe_photos(
        1, {}, list(ids.values()), {"limit": 500}, 7, None, None,
    ))

    assert ok is True
    assert captured["runner"] is tasks_module.run_batch_ocr_gemini
    assert captured["config"]["doc_ids"] == [ids["garden.heic"]]
    assert captured["config"]["metadata_only"] is True
    assert captured["config"]["provider_id"] == 7
    with session_factory() as db:
        garden = db.get(Document, ids["garden.heic"])
        assert garden.ocr_text is None and garden.ocr_status == "pending"   # cleared so the vision route is used
        assert db.get(Document, ids["scan.jpg"]).ocr_text == "Contrat de bail 2020"
        assert db.get(Document, ids["letter.pdf"]).ocr_text is None


def test_reset_blank_photos_clears_placeholder_and_raw_reply_only(session_factory):
    with session_factory() as db:
        db.add_all([
            _doc("a.png", RAW_REPLY_NO_TEXT),
            _doc("b.jpg", "[изображение]"),
            _doc("scan.jpg", "Contrat de bail 2020"),
        ])
        db.commit()
        ids = {d.filename: d.id for d in db.query(Document).all()}

    cleared = tasks_module._reset_blank_photos(list(ids.values()))

    assert sorted(cleared) == sorted([ids["a.png"], ids["b.jpg"]])
    with session_factory() as db:
        assert db.get(Document, ids["a.png"]).ocr_text is None
        assert db.get(Document, ids["scan.jpg"]).ocr_text == "Contrat de bail 2020"


def test_describe_photos_is_a_noop_without_photos(session_factory, monkeypatch):
    with session_factory() as db:
        db.add(_doc("scan.jpg", "Real text here"))
        db.commit()
        doc_id = db.query(Document).one().id

    async def fail_stage(*a, **k):
        raise AssertionError("no Gemini stage expected when there are no photos")

    monkeypatch.setattr(tasks_module, "_captured_stage", fail_stage)
    assert asyncio.run(tasks_module._describe_photos(1, {}, [doc_id], {}, 7, None, None)) is True


def test_describe_photos_resumes_existing_batch_job(session_factory, monkeypatch):
    with session_factory() as db:
        db.add(_doc("garden.jpg", None))
        db.commit()
        doc_id = db.query(Document).one().id
    seen = {}

    async def fake_stage(task_id, runner, config):
        seen.update(config)
        return True

    monkeypatch.setattr(tasks_module, "_captured_stage", fake_stage)
    asyncio.run(tasks_module._describe_photos(1, {}, [doc_id], {}, 7, "gemini_photos", "batches/abc"))
    assert seen["resume_batch_job_id"] == "batches/abc"


def test_heic_opens_and_gets_a_thumbnail(tmp_path, monkeypatch):
    pillow_heif = pytest.importorskip("pillow_heif")
    from app.config import settings
    from app.services.thumbnails import generate_thumbnail

    heic = tmp_path / "20260916_195715.heic"
    pillow_heif.from_pillow(Image.new("RGB", (64, 48), (200, 30, 30))).save(heic)
    monkeypatch.setattr(settings, "library_path", str(tmp_path))

    thumb = generate_thumbnail(str(heic), 5)

    assert thumb is not None
    with Image.open(thumb) as img:
        assert img.format == "JPEG"
