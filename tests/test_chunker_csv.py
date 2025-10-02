"""
Tests for CSV chunking with split_on_rows strategy.
"""
import pytest
from pathlib import Path
from scripts.chunking.chunker_v3 import split
from scripts.chunking.models import Chunk
from scripts.ingestion.csv import load_csv, CsvIngestor
from scripts.ingestion.models import UnsupportedFileError


class TestCsvChunker:
    """Test suite for CSV chunking with split_on_rows strategy."""
    
    def test_csv_simple_chunking(self):
        """Test chunking of a simple CSV file with headers."""
        # Load the CSV
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "simple.csv"
        content, metadata = load_csv(csv_path)
        
        # Verify metadata
        assert metadata["doc_type"] == "csv"
        assert metadata["delimiter"] == ","
        assert metadata["has_headers"] is True
        assert metadata["num_rows"] == 6  # 1 header + 5 data rows
        assert metadata["num_columns"] == 4
        
        # Chunk the content
        chunks = split(content, metadata)
        
        # With min_tokens=150 and max_tokens=800, multiple rows should be grouped
        assert len(chunks) >= 1
        
        # Verify chunk structure
        for chunk in chunks:
            assert isinstance(chunk, Chunk)
            assert chunk.text
            assert chunk.meta["doc_type"] == "csv"
            assert chunk.token_count > 0
            
        # Check that headers are preserved in chunks
        first_chunk = chunks[0]
        assert "Headers:" in first_chunk.text or "Name" in first_chunk.text
    
    def test_csv_large_file_chunking(self):
        """Test chunking of a larger CSV file to verify row grouping."""
        # Load the large CSV
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "large.csv"
        content, metadata = load_csv(csv_path)
        
        # Verify it has many rows
        assert metadata["num_rows"] == 21  # 1 header + 20 data rows
        
        # Chunk the content
        chunks = split(content, metadata)
        
        # With max_tokens=800, should create multiple chunks
        assert len(chunks) >= 1
        
        # Verify chunks respect token limits
        for chunk in chunks:
            assert chunk.token_count <= 800  # max_tokens from rule
            # Most chunks should be close to min_tokens (150) unless it's the last chunk
            if chunk != chunks[-1]:
                assert chunk.token_count >= 150 or len(chunks) == 1
    
    def test_csv_no_headers(self):
        """Test CSV file without headers."""
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "no_headers.csv"
        content, metadata = load_csv(csv_path)
        
        # Verify headers detection
        assert metadata["has_headers"] is False
        
        # Content should not have "Headers:" prefix
        assert "Headers:" not in content
        
        # Should still chunk properly
        chunks = split(content, metadata)
        assert len(chunks) >= 1
    
    def test_csv_different_delimiter(self):
        """Test CSV with semicolon delimiter."""
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "semicolon.csv"
        content, metadata = load_csv(csv_path)
        
        # Verify delimiter detection
        assert metadata["delimiter"] == ";"
        
        # Content should be properly parsed
        assert "Alice Johnson" in content
        assert "Engineering" in content
        
        # Should chunk properly
        chunks = split(content, metadata)
        assert len(chunks) >= 1
    
    def test_csv_chunk_overlap(self):
        """Test that overlap is properly applied between chunks."""
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "large.csv"
        content, metadata = load_csv(csv_path)
        
        chunks = split(content, metadata)
        
        # If we have more than one chunk, verify overlap
        if len(chunks) > 1:
            # The CSV rule specifies overlap=20
            # Check that consecutive chunks have overlapping tokens
            for i in range(1, len(chunks)):
                prev_chunk_tokens = chunks[i-1].text.split()
                curr_chunk_tokens = chunks[i].text.split()
                
                # The overlap should be the last N tokens from previous chunk
                # appearing at the start of current chunk
                overlap_size = min(20, len(prev_chunk_tokens))  # overlap from rule
                if overlap_size > 0:
                    prev_tail = prev_chunk_tokens[-overlap_size:]
                    curr_head = curr_chunk_tokens[:overlap_size]
                    
                    # Some overlap should exist (might not be exact due to row boundaries)
                    common_tokens = set(prev_tail) & set(curr_head)
                    assert len(common_tokens) > 0, "Chunks should have overlapping content"
    
    def test_csv_empty_file(self):
        """Test handling of empty CSV file."""
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "empty.csv"
        
        # Should raise UnsupportedFileError for empty file
        with pytest.raises(UnsupportedFileError, match="empty"):
            load_csv(csv_path)
    
    def test_csv_file_not_found(self):
        """Test handling of non-existent CSV file."""
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "nonexistent.csv"
        
        # Should raise FileNotFoundError
        with pytest.raises(FileNotFoundError):
            load_csv(csv_path)
    
    def test_csv_ingestor_class(self):
        """Test CsvIngestor class directly."""
        ingestor = CsvIngestor()
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "simple.csv"
        
        # Ingest should return list of tuples
        results = ingestor.ingest(str(csv_path))
        
        assert isinstance(results, list)
        assert len(results) == 1  # CSV returns single document
        
        content, metadata = results[0]
        assert isinstance(content, str)
        assert isinstance(metadata, dict)
        assert metadata["doc_type"] == "csv"
    
    def test_csv_row_preservation(self):
        """Test that row structure is preserved in chunks."""
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "simple.csv"
        content, metadata = load_csv(csv_path)
        
        # Check that content preserves row structure
        lines = content.split("\n")
        
        # Should have header line
        assert "Headers:" in lines[0] or "Name" in lines[0]
        
        # Data rows should be formatted with pipe separators
        for line in lines[2:]:  # Skip header and separator
            if line.strip():
                assert "|" in line  # Rows are formatted with pipe separators
    
    def test_split_on_rows_strategy(self):
        """Test that split_on_rows strategy properly splits content by rows."""
        # Create a simple multi-row content
        test_content = """Headers: Name | Age | City
---
Name: John | Age: 30 | City: NYC
Name: Jane | Age: 28 | City: SF
Name: Bob | Age: 35 | City: CHI
Name: Alice | Age: 32 | City: BOS
Name: Charlie | Age: 29 | City: SEA"""
        
        metadata = {
            "doc_type": "csv",
            "has_headers": True
        }
        
        # Split using the chunker
        chunks = split(test_content, metadata)
        
        # Verify chunks were created
        assert len(chunks) >= 1
        
        # Each chunk should contain row data
        for chunk in chunks:
            assert chunk.text
            # Should not contain the separator line alone
            assert chunk.text != "---"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])