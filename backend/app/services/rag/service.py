"""
Retrieval-augmented evidence lookup over a bid's own uploaded documents.

The AI recommendation engine (services/recommendation/engine.py) uses this to
ground its narrative in the bidder's actual paperwork instead of inventing
detail: for a failing or needs-review check it asks "what does this bid's
documents say about X" and gets back the most relevant page-level passages,
each carrying its document id and page number so the officer can jump
straight to the source.

Two backends, chosen automatically:

  - ChromaBackend: a local, persistent ChromaDB collection using its bundled
    embedding model. This is what runs once `pip install -r
    requirements-ai.txt` has been done (see Phase 1/2 handoffs -- that file
    is deliberately separate because sentence-transformers/chromadb/torch are
    a 2GB+ install not everyone will have made yet).
  - KeywordBackend: a dependency-free fallback using term-overlap scoring.
    Works everywhere, always, with no install and no network call, in the
    same spirit as the OCR and portal-adapter graceful-degradation already in
    this codebase (see extraction/pdf_reader.py's tesseract fallback). It is
    a materially worse retriever than embeddings, but a materially worse
    retriever that always runs beats a better one that occasionally crashes a
    demo because a laptop doesn't have the AI extras installed.

Backend choice is decided once, lazily, on first use, and cached -- a broken
Chroma install degrades to the keyword backend rather than raising.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.models.bid import Bid
from app.models.document import BidDocument
from app.services.extraction import pdf_reader

log = get_logger(__name__)

_CHUNK_CHARS = 900
_CHUNK_OVERLAP = 150
_TOKEN_RE = re.compile(r"[a-z0-9]+")


@dataclass
class Chunk:
    chunk_id: str
    document_id: str
    page: int
    text: str


@dataclass
class RetrievedChunk:
    document_id: str
    page: int
    text: str
    score: float


@dataclass
class RagBackend:
    name: str = "base"

    def index(self, bid_id: str, chunks: list[Chunk]) -> None:  # pragma: no cover - interface
        raise NotImplementedError

    def query(self, bid_id: str, text: str, k: int) -> list[RetrievedChunk]:  # pragma: no cover
        raise NotImplementedError


class KeywordBackend(RagBackend):
    """Dependency-free fallback: scores chunks by token overlap with the
    query, weighted so rarer tokens (present in fewer chunks of this bid)
    count for more -- a minimal, in-process approximation of TF-IDF that
    needs nothing beyond the standard library."""

    name = "keyword"

    def __init__(self) -> None:
        self._by_bid: dict[str, list[Chunk]] = {}

    @staticmethod
    def _tokens(text: str) -> set[str]:
        return set(_TOKEN_RE.findall(text.lower()))

    def index(self, bid_id: str, chunks: list[Chunk]) -> None:
        self._by_bid[bid_id] = chunks

    def query(self, bid_id: str, text: str, k: int) -> list[RetrievedChunk]:
        chunks = self._by_bid.get(bid_id, [])
        if not chunks:
            return []
        query_tokens = self._tokens(text)
        if not query_tokens:
            return []

        doc_freq: dict[str, int] = {}
        tokenised = []
        for chunk in chunks:
            toks = self._tokens(chunk.text)
            tokenised.append(toks)
            for t in toks & query_tokens:
                doc_freq[t] = doc_freq.get(t, 0) + 1

        scored: list[RetrievedChunk] = []
        for chunk, toks in zip(chunks, tokenised, strict=True):
            overlap = toks & query_tokens
            if not overlap:
                continue
            score = sum(1.0 / doc_freq[t] for t in overlap)
            scored.append(RetrievedChunk(chunk.document_id, chunk.page, chunk.text, score))

        scored.sort(key=lambda r: r.score, reverse=True)
        return scored[:k]


class ChromaBackend(RagBackend):
    """Thin wrapper over a local, persistent ChromaDB collection."""

    name = "chroma"

    def __init__(self) -> None:
        import chromadb  # noqa: PLC0415 -- imported only when this backend is actually selected

        self._client = chromadb.PersistentClient(path=settings.CHROMA_PERSIST_DIR)
        self._collection = self._client.get_or_create_collection(settings.CHROMA_COLLECTION)

    def index(self, bid_id: str, chunks: list[Chunk]) -> None:
        # Replace this bid's chunks wholesale -- cheap at demo scale and
        # avoids stale chunks from a document that was deleted or reclassified.
        existing = self._collection.get(where={"bid_id": bid_id})
        if existing and existing.get("ids"):
            self._collection.delete(ids=existing["ids"])
        if not chunks:
            return
        self._collection.add(
            ids=[c.chunk_id for c in chunks],
            documents=[c.text for c in chunks],
            metadatas=[{"bid_id": bid_id, "document_id": c.document_id, "page": c.page} for c in chunks],
        )

    def query(self, bid_id: str, text: str, k: int) -> list[RetrievedChunk]:
        result = self._collection.query(query_texts=[text], n_results=k, where={"bid_id": bid_id})
        out: list[RetrievedChunk] = []
        docs = (result.get("documents") or [[]])[0]
        metas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0] if result.get("distances") else [None] * len(docs)
        for text_, meta, dist in zip(docs, metas, distances, strict=True):
            score = 1.0 - dist if dist is not None else 0.0
            out.append(RetrievedChunk(meta.get("document_id"), meta.get("page", 0), text_, score))
        return out


@lru_cache
def _construct_backend() -> RagBackend:
    try:
        backend = ChromaBackend()
        log.info("rag_backend_selected", extra={"backend": "chroma"})
        return backend
    except Exception as exc:  # noqa: BLE001 -- any install/runtime problem degrades gracefully
        log.info(
            "rag_backend_fallback",
            extra={"backend": "keyword", "reason": type(exc).__name__, "detail": str(exc)[:200]},
        )
        return KeywordBackend()


# Chroma can construct cleanly (client + collection created) and only fail
# later, the first time it actually needs its embedding model -- e.g. no
# network to fetch it on a fresh install. `_call` demotes to the keyword
# backend permanently for the rest of this process if that happens, rather
# than raising out of index_bid_documents / retrieve_evidence.
_forced_keyword = KeywordBackend()
_downgraded = False


def _get_backend() -> RagBackend:
    return _forced_keyword if _downgraded else _construct_backend()


def _call(fn_name: str, *args):
    global _downgraded  # noqa: PLW0603
    backend = _get_backend()
    try:
        return getattr(backend, fn_name)(*args)
    except Exception as exc:  # noqa: BLE001
        if backend.name == "keyword":
            raise  # the fallback itself failing is a real bug, not something to hide
        log.warning(
            "rag_backend_runtime_downgrade",
            extra={"backend": backend.name, "reason": type(exc).__name__, "detail": str(exc)[:200]},
        )
        _downgraded = True
        return getattr(_forced_keyword, fn_name)(*args)


def chunk_text(document_id: str, page: int, text: str) -> list[Chunk]:
    text = text.strip()
    if not text:
        return []
    chunks: list[Chunk] = []
    start = 0
    index = 0
    while start < len(text):
        end = min(start + _CHUNK_CHARS, len(text))
        piece = text[start:end].strip()
        if piece:
            chunks.append(Chunk(f"{document_id}:{page}:{index}", document_id, page, piece))
            index += 1
        if end == len(text):
            break
        start = end - _CHUNK_OVERLAP
    return chunks


def index_bid_documents(db: Session, bid: Bid) -> int:
    """(Re)index every document on this bid. Returns the chunk count indexed."""
    documents = db.scalars(select(BidDocument).where(BidDocument.bid_id == bid.id)).all()
    all_chunks: list[Chunk] = []
    for doc in documents:
        absolute_path = settings.storage_path / doc.stored_filename
        if not absolute_path.exists():
            continue
        try:
            text_doc = pdf_reader.extract_text(str(absolute_path))
        except Exception as exc:  # noqa: BLE001 -- indexing must never break the caller
            log.warning("rag_index_read_failed", extra={"document_id": doc.id, "error": str(exc)[:200]})
            continue
        for page in text_doc.pages:
            all_chunks.extend(chunk_text(doc.id, page.page_number, page.text))

    _call("index", bid.id, all_chunks)
    return len(all_chunks)


def retrieve_evidence(db: Session, bid: Bid, query: str, k: int = 4) -> list[RetrievedChunk]:
    """Reindex (cheap at demo scale, and always fresh) then retrieve the top-k
    passages from this bid's own documents relevant to `query`."""
    index_bid_documents(db, bid)
    return _call("query", bid.id, query, k) or []


def backend_name() -> str:
    return _forced_keyword.name if _downgraded else _get_backend().name
