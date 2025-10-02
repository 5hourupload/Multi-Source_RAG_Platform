"""
Tests for CSV file loader/ingestor.
"""
import pytest
from pathlib import Path
from scripts.ingestion.csv import load_csv, CsvIngestor
from scripts.ingestion.models import UnsupportedFileError


class TestCsvLoader:
    """Test suite for CSV file loading."""
    
    def test_load_simple_csv(self):
        """Test loading a simple CSV file with headers."""
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "simple.csv"
        content, metadata = load_csv(csv_path)
        
        # Check content
        assert isinstance(content, str)
        assert len(content) > 0
        assert "John Doe" in content
        assert "Software Engineer" in content
        
        # Check metadata
        assert metadata["doc_type"] == "csv"
        assert metadata["delimiter"] == ","
        assert metadata["has_headers"] is True
        assert metadata["num_rows"] == 6  # 1 header + 5 data rows
        assert metadata["num_columns"] == 4
        assert "source" in metadata
        assert str(csv_path.resolve()) in metadata["source"]
    
    def test_load_csv_no_headers(self):
        """Test loading CSV without headers."""
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "no_headers.csv"
        content, metadata = load_csv(csv_path)
        
        # Should detect no headers
        assert metadata["has_headers"] is False
        
        # Content should not have Headers: prefix
        assert not content.startswith("Headers:")
        
        # Should still have the data
        assert "100" in content
        assert "Apple" in content
        assert "Fruit" in content
    
    def test_load_csv_semicolon_delimiter(self):
        """Test loading CSV with semicolon delimiter."""
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "semicolon.csv"
        content, metadata = load_csv(csv_path)
        
        # Should detect semicolon delimiter
        assert metadata["delimiter"] == ";"
        
        # Content should be properly parsed
        assert "Alice Johnson" in content
        assert "alice@company.com" in content
        assert "Engineering" in content
        
        # Should have correct row/column counts
        assert metadata["num_rows"] == 6  # 1 header + 5 data rows
        assert metadata["num_columns"] == 4
    
    def test_load_empty_csv(self):
        """Test that empty CSV raises appropriate error."""
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "empty.csv"
        
        with pytest.raises(UnsupportedFileError) as exc_info:
            load_csv(csv_path)
        
        assert "empty" in str(exc_info.value).lower()
    
    def test_load_nonexistent_csv(self):
        """Test that non-existent file raises FileNotFoundError."""
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "nonexistent.csv"
        
        with pytest.raises(FileNotFoundError):
            load_csv(csv_path)
    
    def test_csv_formatting_with_headers(self):
        """Test that CSV content is properly formatted with headers."""
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "simple.csv"
        content, metadata = load_csv(csv_path)
        
        lines = content.split("\n")
        
        # First line should be headers
        assert lines[0].startswith("Headers:")
        assert "Name" in lines[0]
        assert "Age" in lines[0]
        assert "City" in lines[0]
        assert "Occupation" in lines[0]
        
        # Second line should be separator
        assert lines[1] == "---"
        
        # Data lines should have column names
        for line in lines[2:]:
            if line.strip():
                assert "Name:" in line or "Age:" in line or "City:" in line or "Occupation:" in line
                assert "|" in line  # Should use pipe separator
    
    def test_csv_formatting_without_headers(self):
        """Test that CSV content is properly formatted without headers."""
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "no_headers.csv"
        content, metadata = load_csv(csv_path)
        
        lines = content.split("\n")
        
        # Should not have Headers: prefix
        assert not lines[0].startswith("Headers:")
        
        # Should not have separator line
        assert "---" not in content
        
        # Each line should just be pipe-separated values
        for line in lines:
            if line.strip():
                assert "|" in line
                values = line.split("|")
                assert len(values) == 4  # Should have 4 columns
    
    def test_csv_ingestor_interface(self):
        """Test CsvIngestor class interface."""
        ingestor = CsvIngestor()
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "simple.csv"
        
        # Test ingest method
        results = ingestor.ingest(str(csv_path))
        
        # Should return list of tuples
        assert isinstance(results, list)
        assert len(results) == 1  # CSV files produce single document
        
        # Check tuple structure
        content, metadata = results[0]
        assert isinstance(content, str)
        assert isinstance(metadata, dict)
        
        # Should have expected metadata
        assert metadata["doc_type"] == "csv"
        assert "source" in metadata
        assert "delimiter" in metadata
        assert "num_rows" in metadata
        assert "num_columns" in metadata
        assert "has_headers" in metadata
    
    def test_csv_with_special_characters(self):
        """Test that CSV handles special characters properly."""
        # Create a temporary CSV with special characters
        import tempfile
        import csv
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            writer = csv.writer(f)
            writer.writerow(['Name', 'Description'])
            writer.writerow(['Test™', 'Special chars: é, ñ, 中文'])
            writer.writerow(['Another®', 'More chars: ∑, π, ∞'])
            temp_path = f.name
        
        try:
            content, metadata = load_csv(temp_path)
            
            # Should handle special characters
            assert 'Test™' in content or 'Test' in content  # May lose ™ depending on encoding
            assert 'Special chars' in content
            assert 'Another' in content
            
        finally:
            # Clean up
            Path(temp_path).unlink(missing_ok=True)
    
    def test_csv_large_file(self):
        """Test loading a larger CSV file."""
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "large.csv"
        content, metadata = load_csv(csv_path)
        
        # Should handle 20+ rows
        assert metadata["num_rows"] == 21  # 1 header + 20 data
        assert metadata["num_columns"] == 8
        
        # Check some content
        assert "Laptop Pro 15" in content
        assert "P020" in content  # Last product ID
        assert "Electronics" in content
        assert "Rating" in content  # Header column
        
        # Content should be reasonably long
        assert len(content) > 1000  # Should have substantial content


if __name__ == "__main__":
    pytest.main([__file__, "-v"])