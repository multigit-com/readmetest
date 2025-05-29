"""
Niestandardowe wyjątki dla README Docker Tester
"""

class ReadmeTesterError(Exception):
    """Bazowa klasa dla wszystkich błędów README Docker Tester"""

    def __init__(self, message: str, context: dict = None):
        super().__init__(message)
        self.context = context or {}

    def __str__(self):
        if self.context:
            context_str = ", ".join(f"{k}={v}" for k, v in self.context.items())
            return f"{super().__str__()} (context: {context_str})"
        return super().__str__()

# Git/Repository errors
class GitError(ReadmeTesterError):
    """Błędy związane z operacjami Git"""
    pass

class RepositoryNotFoundError(GitError):
    """Repozytorium nie zostało znalezione"""
    pass

class CloneError(GitError):
    """Błąd podczas klonowania repozytorium"""
    pass

class InvalidRepositoryError(GitError):
    """Nieprawidłowe repozytorium lub URL"""
    pass

# README parsing errors
class ReadmeError(ReadmeTesterError):
    """Błędy związane z parsowaniem README"""
    pass

class ReadmeNotFoundError(ReadmeError):
    """Plik README nie został znaleziony"""
    pass

class ReadmeParsingError(ReadmeError):
    """Błąd podczas parsowania README"""
    pass

class CommandExtractionError(ReadmeError):
    """Błąd podczas wyciągania komend z README"""
    pass

# Docker errors
class DockerError(ReadmeTesterError):
    """Błędy związane z Docker"""
    pass

class DockerNotAvailableError(DockerError):
    """Docker nie jest dostępny"""
    pass

class ImageBuildError(DockerError):
    """Błąd budowania obrazu Docker"""
    pass

class ContainerError(DockerError):
    """Błąd operacji na kontenerze"""
    pass

class ContainerExecutionError(DockerError):
    """Błąd wykonywania komendy w kontenerze"""

    def __init__(self, command: str, exit_code: int, output: str, context: dict = None):
        self.command = command
        self.exit_code = exit_code
        self.output = output

        message = f"Command '{command}' failed with exit code {exit_code}"
        if context is None:
            context = {}
        context.update({
            'command': command,
            'exit_code': exit_code,
            'output_length': len(output)
        })

        super().__init__(message, context)

# Makefile errors
class MakefileError(ReadmeTesterError):
    """Błędy związane z Makefile"""
    pass

class MakefileNotFoundError(MakefileError):
    """Makefile nie został znaleziony"""
    pass

class MakefileParsingError(MakefileError):
    """Błąd parsowania Makefile"""
    pass

class MakefileValidationError(MakefileError):
    """Błąd walidacji Makefile"""
    pass

class MakefileGenerationError(MakefileError):
    """Błąd generowania Makefile"""
    pass

class MakeTargetError(MakefileError):
    """Błąd wykonywania target w Makefile"""

    def __init__(self, target: str, error_message: str, context: dict = None):
        self.target = target
        self.error_message = error_message

        message = f"Make target '{target}' failed: {error_message}"
        if context is None:
            context = {}
        context.update({
            'target': target,
            'error_message': error_message
        })

        super().__init__(message, context)

# GitHub integration errors
class GitHubError(ReadmeTesterError):
    """Błędy związane z GitHub API"""
    pass

class GitHubAuthError(GitHubError):
    """Błąd autoryzacji GitHub"""
    pass

class GitHubAPIError(GitHubError):
    """Błąd API GitHub"""

    def __init__(self, status_code: int, response_text: str, context: dict = None):
        self.status_code = status_code
        self.response_text = response_text

        message = f"GitHub API error: {status_code}"
        if context is None:
            context = {}
        context.update({
            'status_code': status_code,
            'response_length': len(response_text)
        })

        super().__init__(message, context)

class IssueCreationError(GitHubError):
    """Błąd tworzenia issue na GitHub"""
    pass

class RateLimitError(GitHubError):
    """Przekroczenie limitu API GitHub"""
    pass

# Batch processing errors
class BatchProcessingError(ReadmeTesterError):
    """Błędy związane z przetwarzaniem wsadowym"""
    pass

class URLParsingError(BatchProcessingError):
    """Błąd parsowania pliku z URL"""
    pass

class ProjectValidationError(BatchProcessingError):
    """Błąd walidacji danych projektu"""
    pass

class ParallelExecutionError(BatchProcessingError):
    """Błąd podczas równoległego wykonywania"""
    pass

# Configuration errors
class ConfigurationError(ReadmeTesterError):
    """Błędy konfiguracji"""
    pass

class InvalidConfigError(ConfigurationError):
    """Nieprawidłowa konfiguracja"""
    pass

class ConfigFileError(ConfigurationError):
    """Błąd pliku konfiguracyjnego"""
    pass

# Validation errors
class ValidationError(ReadmeTesterError):
    """Błędy walidacji"""
    pass

class URLValidationError(ValidationError):
    """Nieprawidłowy URL"""
    pass

class ProjectStructureError(ValidationError):
    """Nieprawidłowa struktura projektu"""
    pass

# Analysis errors
class AnalysisError(ReadmeTesterError):
    """Błędy analizy"""
    pass

class CommandAnalysisError(AnalysisError):
    """Błąd analizy komend"""
    pass

class DependencyAnalysisError(AnalysisError):
    """Błąd analizy zależności"""
    pass

# Reporting errors
class ReportingError(ReadmeTesterError):
    """Błędy raportowania"""
    pass

class ReportGenerationError(ReportingError):
    """Błąd generowania raportu"""
    pass

class FileWriteError(ReportingError):
    """Błąd zapisu pliku"""
    pass

# Timeout errors
class TimeoutError(ReadmeTesterError):
    """Błędy timeout"""
    pass

class CommandTimeoutError(TimeoutError):
    """Timeout wykonywania komendy"""

    def __init__(self, command: str, timeout: int, context: dict = None):
        self.command = command
        self.timeout = timeout

        message = f"Command '{command}' timed out after {timeout}s"
        if context is None:
            context = {}
        context.update({
            'command': command,
            'timeout': timeout
        })

        super().__init__(message, context)

class BuildTimeoutError(TimeoutError):
    """Timeout budowania obrazu Docker"""
    pass

# Resource errors
class ResourceError(ReadmeTesterError):
    """Błędy zasobów"""
    pass

class InsufficientResourcesError(ResourceError):
    """Niewystarczające zasoby"""
    pass

class DiskSpaceError(ResourceError):
    """Brak miejsca na dysku"""
    pass

class MemoryError(ResourceError):
    """Błąd pamięci"""
    pass

# Network errors
class NetworkError(ReadmeTesterError):
    """Błędy sieciowe"""
    pass

class ConnectionError(NetworkError):
    """Błąd połączenia"""
    pass

class DownloadError(NetworkError):
    """Błąd pobierania"""
    pass

# User input errors
class UserInputError(ReadmeTesterError):
    """Błędy danych wejściowych użytkownika"""
    pass

class InvalidArgumentError(UserInputError):
    """Nieprawidłowy argument"""
    pass

class MissingRequiredArgumentError(UserInputError):
    """Brakujący wymagany argument"""
    pass

# Helper functions for error handling
def handle_docker_error(func):
    """Decorator do obsługi błędów Docker"""
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            if "docker" in str(e).lower():
                if "not found" in str(e).lower():
                    raise DockerNotAvailableError("Docker nie jest dostępny") from e
                elif "build" in str(e).lower():
                    raise ImageBuildError(f"Błąd budowania obrazu: {e}") from e
                else:
                    raise DockerError(f"Błąd Docker: {e}") from e
            raise
    return wrapper

def handle_git_error(func):
    """Decorator do obsługi błędów Git"""
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            error_msg = str(e).lower()
            if any(keyword in error_msg for keyword in ["not found", "does not exist", "404"]):
                raise RepositoryNotFoundError(f"Repozytorium nie znalezione: {e}") from e
            elif "clone" in error_msg:
                raise CloneError(f"Błąd klonowania: {e}") from e
            elif any(keyword in error_msg for keyword in ["invalid", "malformed", "bad"]):
                raise InvalidRepositoryError(f"Nieprawidłowe repozytorium: {e}") from e
            else:
                raise GitError(f"Błąd Git: {e}") from e
    return wrapper

def handle_github_api_error(func):
    """Decorator do obsługi błędów GitHub API"""
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            error_msg = str(e).lower()
            if "401" in error_msg or "unauthorized" in error_msg:
                raise GitHubAuthError("Błąd autoryzacji GitHub - sprawdź token") from e
            elif "403" in error_msg and "rate limit" in error_msg:
                raise RateLimitError("Przekroczono limit API GitHub") from e
            elif any(code in error_msg for code in ["400", "404", "422", "500"]):
                raise GitHubAPIError(0, str(e)) from e
            else:
                raise GitHubError(f"Błąd GitHub: {e}") from e
    return wrapper

def create_error_context(**kwargs) -> dict:
    """Utwórz kontekst błędu z podanych argumentów"""
    return {k: v for k, v in kwargs.items() if v is not None}

def format_error_for_user(error: Exception) -> str:
    """Sformatuj błąd w przyjazny sposób dla użytkownika"""
    if isinstance(error, ReadmeTesterError):
        return str(error)
    elif isinstance(error, FileNotFoundError):
        return f"Nie znaleziono pliku: {error.filename}"
    elif isinstance(error, PermissionError):
        return f"Brak uprawnień: {error}"
    elif isinstance(error, OSError):
        return f"Błąd systemu: {error}"
    else:
        return f"Nieoczekiwany błąd: {type(error).__name__}: {error}"

# Error categories for reporting
ERROR_CATEGORIES = {
    GitError: "git",
    DockerError: "docker",
    MakefileError: "makefile",
    GitHubError: "github",
    BatchProcessingError: "batch",
    ConfigurationError: "config",
    ValidationError: "validation",
    TimeoutError: "timeout",
    NetworkError: "network",
    ResourceError: "resource"
}

def get_error_category(error: Exception) -> str:
    """Zwróć kategorię błędu"""
    for error_class, category in ERROR_CATEGORIES.items():
        if isinstance(error, error_class):
            return category
    return "unknown"