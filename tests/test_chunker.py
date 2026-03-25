"""Tests for rag/chunker.py — text splitting logic."""

from haier_agent.rag.chunker import chunk_text, _add_overlap


class TestChunkText:
    def test_short_text_returns_single_chunk(self):
        result = chunk_text("hello world", chunk_size=512)
        assert result == ["hello world"]

    def test_empty_text_returns_empty(self):
        assert chunk_text("") == []
        assert chunk_text("   ") == []

    def test_splits_on_double_newline(self):
        text = "Paragraph one.\n\nParagraph two.\n\nParagraph three."
        result = chunk_text(text, chunk_size=30, chunk_overlap=0)
        assert len(result) >= 2
        assert "Paragraph one." in result[0]

    def test_splits_on_chinese_period(self):
        text = "第一段内容。第二段内容。第三段内容。第四段内容。"
        result = chunk_text(text, chunk_size=15, chunk_overlap=0)
        assert len(result) >= 2

    def test_fallback_hard_split(self):
        # No separators match — should fall back to character split
        text = "a" * 100
        result = chunk_text(text, chunk_size=30, chunk_overlap=5)
        assert len(result) >= 3
        # Each chunk should be <= chunk_size
        for chunk in result:
            assert len(chunk) <= 30

    def test_overlap_applied(self):
        text = "AAAA\n\nBBBB\n\nCCCC"
        result = chunk_text(text, chunk_size=10, chunk_overlap=2)
        assert len(result) >= 2
        # Second chunk should start with tail of first chunk
        if len(result) >= 2:
            assert result[1].startswith(result[0][-2:])

    def test_chunk_size_respected(self):
        text = "word " * 200  # 1000 chars
        result = chunk_text(text, chunk_size=100, chunk_overlap=10)
        for chunk in result:
            # With overlap, chunks may be slightly larger, but should be reasonable
            assert len(chunk) <= 120  # 100 + 10 overlap + margin


class TestAddOverlap:
    def test_single_chunk_unchanged(self):
        assert _add_overlap(["hello"], 10) == ["hello"]

    def test_no_overlap(self):
        assert _add_overlap(["a", "b"], 0) == ["a", "b"]

    def test_overlap_prepended(self):
        result = _add_overlap(["1234567890", "abcdefghij"], 3)
        assert result[0] == "1234567890"
        assert result[1] == "890abcdefghij"

    def test_empty_list(self):
        assert _add_overlap([], 5) == []
