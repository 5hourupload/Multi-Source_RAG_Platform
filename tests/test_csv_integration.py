"""
Integration test for CSV ingestion through the full pipeline.
"""
import pytest
from pathlib import Path
from scripts.ingestion.manager import IngestionManager
from scripts.chunking.chunker_v3 import split


class TestCsvIntegration:
    """Test CSV integration with the ingestion manager."""
    
    def test_csv_ingestion_manager(self):
        """Test that CSV files are properly ingested through the manager."""
        manager = IngestionManager()
        csv_dir = Path(__file__).parent / "fixtures" / "csv"
        
        # Ingest all CSV files in the directory
        raw_docs = manager.ingest_path(csv_dir)
        
        # Should find at least the non-empty CSV files
        csv_docs = [doc for doc in raw_docs if doc.metadata.get('doc_type') == 'csv']
        assert len(csv_docs) >= 3  # simple.csv, large.csv, no_headers.csv, semicolon.csv
        
        # Check each CSV document
        for doc in csv_docs:
            # Should have content
            assert doc.content
            
            # Should have proper metadata
            assert doc.metadata['doc_type'] == 'csv'
            assert 'source_filepath' in doc.metadata
            assert 'delimiter' in doc.metadata
            assert 'num_rows' in doc.metadata
            assert 'num_columns' in doc.metadata
            assert 'has_headers' in doc.metadata
            
            # Should be chunkable
            chunks = split(doc.content, doc.metadata)
            assert len(chunks) >= 1
            
            # Each chunk should have content
            for chunk in chunks:
                assert chunk.text
                assert chunk.meta['doc_type'] == 'csv'
                assert chunk.token_count > 0
    
    def test_csv_mixed_directory(self):
        """Test ingesting a directory with CSV and other file types."""
        manager = IngestionManager()
        
        # Create a temporary directory with mixed files
        import tempfile
        import csv
        
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir_path = Path(tmpdir)
            
            # Create a CSV file
            csv_file = tmpdir_path / "test.csv"
            with open(csv_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(['Name', 'Value'])
                writer.writerow(['Test1', '100'])
                writer.writerow(['Test2', '200'])
            
            # Create a text file
            txt_file = tmpdir_path / "test.txt"
            txt_file.write_text("This is a text file.\n\nWith multiple paragraphs.")
            
            # Ingest the directory
            raw_docs = manager.ingest_path(tmpdir_path)
            
            # Should find both files (if txt is supported)
            csv_docs = [doc for doc in raw_docs if doc.metadata.get('doc_type') == 'csv']
            assert len(csv_docs) == 1
            
            # Check CSV document
            csv_doc = csv_docs[0]
            assert "Test1" in csv_doc.content
            assert "100" in csv_doc.content
            assert csv_doc.metadata['num_rows'] == 3  # header + 2 data rows
    
    def test_csv_chunking_with_rules(self):
        """Test that CSV chunking respects the rules in chunk_rules.yaml."""
        from scripts.chunking.rules_v3 import get_rule
        
        # Get the CSV rule
        csv_rule = get_rule("csv")
        
        # Verify rule parameters
        assert csv_rule.strategy == "split_on_rows"
        assert csv_rule.min_tokens == 150
        assert csv_rule.max_tokens == 800
        assert csv_rule.overlap == 20
        
        # Load and chunk a CSV file
        csv_path = Path(__file__).parent / "fixtures" / "csv" / "large.csv"
        from scripts.ingestion.csv import load_csv
        
        content, metadata = load_csv(csv_path)
        chunks = split(content, metadata)
        
        # Verify chunks respect the rules
        for i, chunk in enumerate(chunks):
            # Check token limits
            assert chunk.token_count <= csv_rule.max_tokens, f"Chunk {i} exceeds max_tokens"
            
            # All but last chunk should meet min_tokens (unless there's only one chunk)
            if i < len(chunks) - 1:
                assert chunk.token_count >= csv_rule.min_tokens, f"Chunk {i} below min_tokens"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])