"""
Batch processing module - przetwarzanie wielu projektów
"""

from .batch_processor import BatchProcessor
from .url_parser import URLParser
from .aggregator import ResultsAggregator

__all__ = [
    "BatchProcessor",
    "URLParser",
    "ResultsAggregator"
]