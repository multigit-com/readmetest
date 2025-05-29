"""
README Docker Tester - Automatyczny tester projektów Python w Docker

Narzędzie do automatycznego testowania instrukcji z README w izolowanym środowisku Docker,
z obsługą batch processing, generowania Makefile i integracji z GitHub.
"""

__version__ = "0.1.0"
__author__ = "README Docker Tester Team"
__email__ = "contact@readme-docker-tester.com"
__license__ = "MIT"
__url__ = "https://github.com/yourusername/readme-docker-tester"

# Główne klasy API
from .core.tester import ReadmeTester
from .batch.batch_processor import BatchProcessor
from .makefile.generator import MakefileGenerator
from .makefile.validator import MakefileValidator
from .github.issue_creator import GitHubIssueCreator
from .config import Config

# Wyjątki
from .exceptions import (
    ReadmeTesterError,
    GitError,
    DockerError,
    MakefileError,
    GitHubError,
    ValidationError
)

# Narzędzia
from .utils.logger import get_logger, setup_logging

__all__ = [
    # Główne klasy
    "ReadmeTester",
    "BatchProcessor",
    "MakefileGenerator",
    "MakefileValidator",
    "GitHubIssueCreator",
    "Config",

    # Wyjątki
    "ReadmeTesterError",
    "GitError",
    "DockerError",
    "MakefileError",
    "GitHubError",
    "ValidationError",

    # Narzędzia
    "get_logger",
    "setup_logging",

    # Metadane
    "__version__",
    "__author__",
    "__license__"
]

# Setup domyślnego loggera
_default_logger = get_logger("readme_tester")
_default_logger.info(f"README Docker Tester v{__version__} zainicjalizowany")