"""
CSV file ingestion module for RAG platform.
"""
import csv
from pathlib import Path
from typing import List, Tuple, Dict, Any
from scripts.ingestion.models import AbstractIngestor, UnsupportedFileError


class CsvIngestor(AbstractIngestor):
    """
    Ingestor for CSV files.
    
    This ingestor reads CSV files and returns the content as a formatted string
    with metadata. The content is formatted to preserve the tabular structure
    while being suitable for text-based chunking.
    """
    
    def ingest(self, filepath: str) -> List[Tuple[str, Dict[str, Any]]]:
        """
        Ingests a CSV file and returns its content with metadata.
        
        Args:
            filepath: Path to the CSV file to ingest.
            
        Returns:
            A list containing a single tuple with the CSV content as a formatted
            string and associated metadata.
            
        Raises:
            FileNotFoundError: If the file does not exist.
            UnsupportedFileError: If the file cannot be read as CSV.
        """
        path = Path(filepath)
        
        if not path.exists():
            raise FileNotFoundError(f"File not found: {filepath}")
        
        if not path.suffix.lower() == '.csv':
            raise UnsupportedFileError(f"File {filepath} is not a CSV file")
        
        try:
            # Detect delimiter and read the CSV
            with open(path, 'r', encoding='utf-8', errors='replace') as file:
                # Read a sample to detect delimiter
                sample = file.read(4096)
                file.seek(0)
                
                # Try to detect delimiter
                sniffer = csv.Sniffer()
                try:
                    dialect = sniffer.sniff(sample)
                    delimiter = dialect.delimiter
                except csv.Error:
                    # Default to comma if detection fails
                    delimiter = ','
                
                # Read the CSV
                reader = csv.reader(file, delimiter=delimiter)
                rows = list(reader)
                
                if not rows:
                    raise UnsupportedFileError(f"CSV file {filepath} is empty")
                
                # Format the content
                # Include headers if present (first row is typically headers)
                formatted_rows = []
                
                # Check if first row looks like headers (all non-numeric)
                has_headers = False
                if rows:
                    first_row = rows[0]
                    has_headers = all(
                        not cell.replace('.', '', 1).replace('-', '', 1).isdigit() 
                        for cell in first_row if cell.strip()
                    )
                
                if has_headers:
                    # Format with headers
                    headers = rows[0]
                    formatted_rows.append("Headers: " + " | ".join(headers))
                    formatted_rows.append("---")
                    
                    for row in rows[1:]:
                        # Format each row with column names
                        row_items = []
                        for i, cell in enumerate(row):
                            if i < len(headers) and headers[i]:
                                row_items.append(f"{headers[i]}: {cell}")
                            else:
                                row_items.append(cell)
                        formatted_rows.append(" | ".join(row_items))
                else:
                    # Format without headers
                    for row in rows:
                        formatted_rows.append(" | ".join(row))
                
                # Join rows with newlines
                content = "\n".join(formatted_rows)
                
                # Create metadata
                metadata = {
                    'source': str(path.resolve()),
                    'doc_type': 'csv',
                    'delimiter': delimiter,
                    'num_rows': len(rows),
                    'num_columns': len(rows[0]) if rows else 0,
                    'has_headers': has_headers
                }
                
                return [(content, metadata)]
                
        except UnicodeDecodeError as e:
            raise UnsupportedFileError(
                f"Failed to decode CSV file {filepath}: {e}"
            ) from e
        except Exception as e:
            raise UnsupportedFileError(
                f"Failed to read CSV file {filepath}: {e}"
            ) from e


def load_csv(path: str | Path) -> Tuple[str, Dict[str, Any]]:
    """
    Load a CSV file and return its content and metadata.
    
    This is a convenience function that creates a CsvIngestor instance
    and calls its ingest method.
    
    Args:
        path: Path to the CSV file.
        
    Returns:
        A tuple containing the CSV content as a formatted string and metadata.
        
    Raises:
        FileNotFoundError: If the file does not exist.
        UnsupportedFileError: If the file cannot be read as CSV.
    """
    ingestor = CsvIngestor()
    results = ingestor.ingest(str(path))
    # Return the first (and only) result
    return results[0]