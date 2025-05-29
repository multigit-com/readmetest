"""
Konfiguracja logowania dla README Docker Tester
"""

import logging
import sys
from pathlib import Path
from typing import Optional
from datetime import datetime
import colorama
from colorama import Fore, Style

# Inicjalizuj colorama
colorama.init(autoreset=True)

class ColoredFormatter(logging.Formatter):
    """Formatter z kolorowaniem dla różnych poziomów logów"""

    COLORS = {
        'DEBUG': Fore.CYAN,
        'INFO': Fore.GREEN,
        'WARNING': Fore.YELLOW,
        'ERROR': Fore.RED,
        'CRITICAL': Fore.MAGENTA + Style.BRIGHT,
    }

    def format(self, record):
        # Dodaj kolor do nazwy poziomu
        level_color = self.COLORS.get(record.levelname, '')
        record.levelname = f"{level_color}{record.levelname}{Style.RESET_ALL}"

        # Formatuj wiadomość
        return super().format(record)

def setup_logging(verbose: bool = False,
                 log_file: Optional[Path] = None,
                 console_level: str = "INFO") -> logging.Logger:
    """
    Skonfiguruj system logowania

    Args:
        verbose: Czy włączyć verbose logging (DEBUG level)
        log_file: Ścieżka do pliku logów (opcjonalnie)
        console_level: Poziom logowania dla konsoli

    Returns:
        Skonfigurowany logger
    """
    # Określ poziom logowania
    if verbose:
        level = logging.DEBUG
    else:
        level = getattr(logging, console_level.upper(), logging.INFO)

    # Usuń istniejące handlery
    root_logger = logging.getLogger()
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # Formatter dla konsoli
    console_formatter = ColoredFormatter(
        fmt='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%H:%M:%S'
    )

    # Handler dla konsoli
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(console_formatter)

    # Konfiguruj root logger
    root_logger.setLevel(logging.DEBUG)  # Zawsze DEBUG na poziomie root
    root_logger.addHandler(console_handler)

    # Handler dla pliku (jeśli podano)
    if log_file:
        log_file = Path(log_file)
        log_file.parent.mkdir(parents=True, exist_ok=True)

        file_formatter = logging.Formatter(
            fmt='%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)  # Zawsze DEBUG do pliku
        file_handler.setFormatter(file_formatter)
        root_logger.addHandler(file_handler)

    # Skonfiguruj specific loggers
    _configure_specific_loggers()

    logger = get_logger("setup")
    logger.info("Logging skonfigurowane pomyślnie")
    if verbose:
        logger.debug("Verbose logging włączony")
    if log_file:
        logger.info(f"Logi zapisywane do: {log_file}")

    return root_logger

def _configure_specific_loggers():
    """Skonfiguruj specific loggers dla różnych komponentów"""

    # Docker logger - mniej verbose
    docker_logger = logging.getLogger('docker')
    docker_logger.setLevel(logging.WARNING)

    # Git logger
    git_logger = logging.getLogger('git')
    git_logger.setLevel(logging.INFO)

    # Requests - tylko błędy
    requests_logger = logging.getLogger('requests')
    requests_logger.setLevel(logging.WARNING)

    # urllib3 - tylko błędy
    urllib3_logger = logging.getLogger('urllib3')
    urllib3_logger.setLevel(logging.WARNING)

def get_logger(name: str) -> logging.Logger:
    """
    Pobierz logger dla konkretnego modułu

    Args:
        name: Nazwa modułu/komponentu

    Returns:
        Skonfigurowany logger
    """
    return logging.getLogger(f"readme_tester.{name}")

def log_function_call(func):
    """Decorator do logowania wywołań funkcji (tylko w DEBUG)"""
    def wrapper(*args, **kwargs):
        logger = get_logger(func.__module__)
        logger.debug(f"Wywołanie: {func.__name__}(args={len(args)}, kwargs={list(kwargs.keys())})")

        try:
            result = func(*args, **kwargs)
            logger.debug(f"Zakończono: {func.__name__} -> {type(result).__name__}")
            return result
        except Exception as e:
            logger.error(f"Błąd w {func.__name__}: {e}")
            raise

    return wrapper

def log_execution_time(func):
    """Decorator do logowania czasu wykonania"""
    def wrapper(*args, **kwargs):
        logger = get_logger(func.__module__)
        start_time = datetime.now()

        try:
            result = func(*args, **kwargs)
            execution_time = (datetime.now() - start_time).total_seconds()
            logger.info(f"{func.__name__} wykonane w {execution_time:.2f}s")
            return result
        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            logger.error(f"{func.__name__} błąd po {execution_time:.2f}s: {e}")
            raise

    return wrapper

class LogContext:
    """Context manager dla logowania operacji"""

    def __init__(self, logger: logging.Logger, operation: str, level: int = logging.INFO):
        self.logger = logger
        self.operation = operation
        self.level = level
        self.start_time = None

    def __enter__(self):
        self.start_time = datetime.now()
        self.logger.log(self.level, f"Rozpoczynam: {self.operation}")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        execution_time = (datetime.now() - self.start_time).total_seconds()

        if exc_type is None:
            self.logger.log(self.level, f"Zakończono: {self.operation} ({execution_time:.2f}s)")
        else:
            self.logger.error(f"Błąd w: {self.operation} po {execution_time:.2f}s - {exc_val}")

        return False  # Nie suppress exceptions

def setup_file_logger(log_file: Path, name: str = None) -> logging.Logger:
    """
    Utwórz dedykowany logger zapisujący do pliku

    Args:
        log_file: Ścieżka do pliku logów
        name: Nazwa loggera (opcjonalnie)

    Returns:
        Logger zapisujący do pliku
    """
    if name is None:
        name = f"file_{log_file.stem}"

    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    # Usuń istniejące handlery
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)

    # Utwórz katalog jeśli nie istnieje
    log_file.parent.mkdir(parents=True, exist_ok=True)

    # Formatter dla pliku
    formatter = logging.Formatter(
        fmt='%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Handler
    handler = logging.FileHandler(log_file, encoding='utf-8')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    # Nie propaguj do parent loggers
    logger.propagate = False

    return logger

class SessionLogger:
    """Logger dla sesji testowania z automatycznym zarządzaniem plikami"""

    def __init__(self, base_dir: Path, session_id: str):
        self.base_dir = Path(base_dir)
        self.session_id = session_id
        self.logs_dir = self.base_dir / "logs"
        self.logs_dir.mkdir(parents=True, exist_ok=True)

        # Główny plik logów sesji
        self.session_log_file = self.logs_dir / f"session_{session_id}.log"
        self.session_logger = setup_file_logger(self.session_log_file, f"session_{session_id}")

        # Logger dla błędów
        self.error_log_file = self.logs_dir / f"errors_{session_id}.log"
        self.error_logger = setup_file_logger(self.error_log_file, f"errors_{session_id}")
        self.error_logger.setLevel(logging.ERROR)

    def log_session_start(self, context: dict = None):
        """Loguj rozpoczęcie sesji"""
        self.session_logger.info(f"=== ROZPOCZĘCIE SESJI {self.session_id} ===")
        if context:
            for key, value in context.items():
                self.session_logger.info(f"{key}: {value}")

    def log_session_end(self, summary: dict = None):
        """Loguj zakończenie sesji"""
        if summary:
            self.session_logger.info("=== PODSUMOWANIE SESJI ===")
            for key, value in summary.items():
                self.session_logger.info(f"{key}: {value}")
        self.session_logger.info(f"=== ZAKOŃCZENIE SESJI {self.session_id} ===")

    def log_project_start(self, project_name: str, project_url: str):
        """Loguj rozpoczęcie testowania projektu"""
        self.session_logger.info(f"--- Rozpoczęcie projektu: {project_name} ---")
        self.session_logger.info(f"URL: {project_url}")

    def log_project_end(self, project_name: str, status: str, execution_time: float):
        """Loguj zakończenie testowania projektu"""
        self.session_logger.info(f"--- Zakończenie projektu: {project_name} - {status} ({execution_time:.2f}s) ---")

    def log_error(self, project_name: str, error: str, context: dict = None):
        """Loguj błąd dla konkretnego projektu"""
        self.error_logger.error(f"PROJEKT: {project_name}")
        self.error_logger.error(f"BŁĄD: {error}")
        if context:
            self.error_logger.error(f"KONTEKST: {context}")
        self.error_logger.error("---")

    def get_log_files(self) -> dict:
        """Zwróć ścieżki do plików logów"""
        return {
            'session_log': self.session_log_file,
            'error_log': self.error_log_file,
            'logs_dir': self.logs_dir
        }

    def cleanup_old_logs(self, keep_days: int = 7):
        """Usuń stare pliki logów"""
        cutoff_time = datetime.now().timestamp() - (keep_days * 24 * 3600)

        for log_file in self.logs_dir.glob("*.log"):
            try:
                if log_file.stat().st_mtime < cutoff_time:
                    log_file.unlink()
                    self.session_logger.debug(f"Usunięto stary log: {log_file}")
            except Exception as e:
                self.session_logger.warning(f"Nie można usunąć {log_file}: {e}")

# Eksportowane funkcje/klasy
__all__ = [
    'setup_logging',
    'get_logger',
    'log_function_call',
    'log_execution_time',
    'LogContext',
    'SessionLogger',
    'setup_file_logger'
]