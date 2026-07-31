"""Pins services/embeddings.py::get_vectors against a real ChromaDB response shape.

Doc: docs/duplicates.md — text-similarity scoring reads raw vectors via
get_vectors() instead of one ANN query per pair.
Rule: ChromaDB returns "embeddings" as a numpy array once fetched (confirmed
against a real collection), not a plain list. `x or []` is a classic footgun
here: bool(numpy_array) raises ValueError for arrays with more than one
element, so any array-returning path must be checked with `is None`, never
`or`/plain truthiness.
"""
import numpy as np

from app.services import embeddings as emb


class _FakeCollection:
    def __init__(self, ids, vectors):
        self._ids = ids
        self._vectors = vectors

    def get(self, ids, include):
        return {"ids": self._ids, "embeddings": np.array(self._vectors)}


def test_get_vectors_handles_numpy_embeddings_array_without_raising(monkeypatch):
    monkeypatch.setattr(
        emb, "_get_collection",
        lambda: _FakeCollection(ids=["1", "2"], vectors=[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]),
    )
    result = emb.get_vectors([1, 2])
    assert set(result.keys()) == {1, 2}
    assert list(result[1]) == [1.0, 0.0, 0.0]


def test_get_vectors_empty_collection_returns_empty_dict(monkeypatch):
    monkeypatch.setattr(emb, "_get_collection", lambda: _FakeCollection(ids=[], vectors=[]))
    assert emb.get_vectors([1, 2]) == {}


def test_get_vectors_empty_input_short_circuits(monkeypatch):
    monkeypatch.setattr(emb, "_get_collection", lambda: _FakeCollection(ids=["1"], vectors=[[1.0]]))
    assert emb.get_vectors([]) == {}
