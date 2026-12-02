"""
The RAG layer's chunking and its dependency-free fallback retriever.

Deliberately does not test ChromaBackend directly -- whether it's available
depends on whether requirements-ai.txt has been installed on this machine
(see services/rag/service.py's module docstring), and the point of the
fallback is that the caller-facing behaviour (index_bid_documents /
retrieve_evidence) is correct either way. backend_name() lets a test or the
API report which one is actually active without asserting a specific one.
"""

from __future__ import annotations

from app.services.rag.service import Chunk, KeywordBackend, chunk_text


def test_chunk_text_splits_long_text_with_overlap():
    text = "word " * 500  # well over one chunk's worth of characters
    chunks = chunk_text("doc-1", 1, text)
    assert len(chunks) > 1
    assert all(c.document_id == "doc-1" and c.page == 1 for c in chunks)


def test_chunk_text_returns_nothing_for_blank_page():
    assert chunk_text("doc-1", 1, "   \n  ") == []


def test_keyword_backend_ranks_the_more_relevant_chunk_first():
    backend = KeywordBackend()
    chunks = [
        Chunk("c1", "doc-1", 1, "This document is a GST registration certificate for the bidder."),
        Chunk("c2", "doc-1", 2, "This page discusses unrelated shipping terms and delivery schedules."),
    ]
    backend.index("bid-1", chunks)
    results = backend.query("bid-1", "GST registration certificate", k=2)
    assert results
    assert results[0].document_id == "doc-1"
    assert results[0].page == 1


def test_keyword_backend_returns_nothing_for_an_unindexed_bid():
    backend = KeywordBackend()
    assert backend.query("no-such-bid", "anything", k=3) == []


def test_keyword_backend_returns_nothing_when_query_has_no_overlap():
    backend = KeywordBackend()
    backend.index("bid-1", [Chunk("c1", "doc-1", 1, "alpha beta gamma")])
    assert backend.query("bid-1", "zzz yyy xxx", k=3) == []
