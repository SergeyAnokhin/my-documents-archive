from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_
from typing import Optional
from pathlib import Path

from ..database import get_db
from ..models import Document, DocumentDuplicate
from ..schemas import DocumentOut, DocumentList, DuplicatePairList, DuplicatePairOut, FolderTreeNode, PatchTypeRequest, PatchDateRequest
from ..services.storage import infer_document_date
from ..services.folder_tree import build_folder_tree

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("", response_model=DocumentList)
def list_documents(
    page: int = Query(1, ge=1),
    page_size: int = Query(24, ge=1, le=100),
    year: Optional[int] = None,
    month: Optional[int] = None,
    document_type: Optional[str] = None,
    language: Optional[str] = None,
    ocr_status: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(Document).filter(Document.is_deleted == False)

    if year:
        from sqlalchemy import extract
        q = q.filter(extract("year", Document.added_at) == year)
    if month:
        from sqlalchemy import extract
        q = q.filter(extract("month", Document.added_at) == month)
    if document_type:
        q = q.filter(Document.document_type == document_type)
    if language:
        q = q.filter(Document.language == language)
    if ocr_status:
        q = q.filter(Document.ocr_status == ocr_status)

    total = q.count()
    items = (
        q.order_by(Document.added_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return DocumentList(items=items, total=total, page=page, page_size=page_size)


@router.get("/tree", response_model=FolderTreeNode)
def get_folder_tree(db: Session = Depends(get_db)):
    """Full library folder structure for the Explorer-style folder-browse view."""
    return build_folder_tree(db)


@router.get("/duplicates", response_model=DuplicatePairList)
def list_duplicate_pairs(
    min_score: float = Query(72.0, ge=0, le=100),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Candidate duplicate pairs, highest combined_score first.

    Reads from the document_duplicates cache table populated by the
    `find_duplicates` task — nothing is computed on the fly.
    """
    q = (
        db.query(DocumentDuplicate)
        .filter(DocumentDuplicate.combined_score >= min_score)
        .order_by(DocumentDuplicate.combined_score.desc())
    )
    total = q.count()
    rows = q.offset(offset).limit(limit).all()

    doc_ids = {i for r in rows for i in (r.doc_id_a, r.doc_id_b)}
    docs = {
        d.id: d for d in
        db.query(Document).filter(Document.id.in_(doc_ids), Document.is_deleted == False)
    }
    items = []
    for r in rows:
        doc_a, doc_b = docs.get(r.doc_id_a), docs.get(r.doc_id_b)
        if not doc_a or not doc_b:
            continue
        items.append(DuplicatePairOut(
            id=r.id,
            doc_a=DocumentOut.model_validate(doc_a),
            doc_b=DocumentOut.model_validate(doc_b),
            image_score=r.image_score,
            text_score=r.text_score,
            combined_score=r.combined_score,
        ))
    return DuplicatePairList(items=items, total=total)


@router.get("/tags", response_model=list[str])
def list_tags(db: Session = Depends(get_db)):
    """Distinct tags across the whole library, for tag-input autocomplete."""
    rows = db.query(Document.tags).filter(Document.is_deleted == False, Document.tags.isnot(None)).all()
    tag_set: set[str] = set()
    for (tags,) in rows:
        if tags:
            tag_set.update(tags)
    return sorted(tag_set)


@router.get("/{doc_id}", response_model=DocumentOut)
def get_document(doc_id: int, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id, Document.is_deleted == False).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@router.delete("/{doc_id}", status_code=204)
def delete_document(doc_id: int, db: Session = Depends(get_db)):
    """Hard-delete a document: removes the source file, thumbnail, embedding, and DB row."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    try:
        Path(doc.filepath).unlink(missing_ok=True)
    except OSError:
        pass
    if doc.thumbnail_path:
        try:
            Path(doc.thumbnail_path).unlink(missing_ok=True)
        except OSError:
            pass

    from ..services.embeddings import delete_document as delete_embedding
    delete_embedding(doc_id)

    db.query(DocumentDuplicate).filter(
        or_(DocumentDuplicate.doc_id_a == doc_id, DocumentDuplicate.doc_id_b == doc_id)
    ).delete()

    db.delete(doc)
    db.commit()


@router.patch("/{doc_id}/type")
def update_type(doc_id: int, body: PatchTypeRequest, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id, Document.is_deleted == False).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    doc.document_type = body.document_type.strip()
    doc.manually_classified = True
    doc.classification_source = "manual"
    db.commit()
    db.refresh(doc)
    return DocumentOut.model_validate(doc)


@router.patch("/{doc_id}/date")
def update_date(doc_id: int, body: PatchDateRequest, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id, Document.is_deleted == False).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if body.date is not None:
        doc.document_date = body.date
    else:
        doc.document_date = infer_document_date(Path(doc.filepath))
    db.commit()
    db.refresh(doc)
    return DocumentOut.model_validate(doc)


@router.patch("/{doc_id}/tags")
def update_tags(doc_id: int, tags: list[str], db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id, Document.is_deleted == False).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    doc.tags = tags
    db.commit()
    db.refresh(doc)
    return DocumentOut.model_validate(doc)


@router.get("/{doc_id}/download")
def download_document(doc_id: int, inline: bool = False, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id, Document.is_deleted == False).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    path = Path(doc.filepath)
    if not path.exists():
        raise HTTPException(status_code=404, detail="File not found on disk")
    # inline=1 lets the OCR Lab embed PDFs/images instead of forcing a download.
    # no-cache on inline: browser must revalidate via ETag before serving from cache,
    # so after a transform the fresh file is shown immediately (304 if unchanged, 200 if not).
    headers = {"Cache-Control": "no-cache"} if inline else {}
    return FileResponse(
        path=str(path),
        filename=doc.filename,
        media_type=doc.mime_type or "application/octet-stream",
        content_disposition_type="inline" if inline else "attachment",
        headers=headers,
    )
