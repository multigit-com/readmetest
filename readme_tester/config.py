"""
Zarządzanie konfiguracją README Docker Tester
"""

import os
import yaml
from pathlib import Path
from typing import Dict, Any, Optional, Union
from dataclasses import dataclass, field, asdict
from .utils.logger import get_logger

logger = get_logger(__name__)

@dataclass
class DockerConfig:
    """Konfiguracja Docker"""
    python_version: str = "3.9"
    build_timeout: int = 600
    command_timeout: int = 300
    auto_cleanup: bool = True
    memory_limit: int = 512
    cpu_limit: float = 1.0

@dataclass
class ReadmeConfig:
    """Konfiguracja parsowania README"""
    filenames: list = field(default_factory=lambda: [
        "README.md", "readme.md", "README.rst", "README.txt",
        "INSTALL.md", "INSTALLATION.md"
    ])
    code_block_patterns: list = field(default_factory=lambda: [
        r'```(?:bash|shell|console|sh)?\n(.*?)```',
        r'~~~(?:bash|shell|console|sh)?\n(.*?)~~~',
        r'    (.+)'  # Indent-based code blocks
    ])
    skip_commands: list = field(default_factory=lambda: [
        r'^#.*',           # Komentarze
        r'^//.*',          # Komentarze JS style
        r'^\s*$',          # Puste linie
        r'^cd\s+.*',       # cd komendy
        r'^source\s+.*',   # source komendy
        r'^export\s+.*'    # export zmiennych
    ])
    auto_discover_commands: bool = True

@dataclass
class LoggingConfig:
    """Konfiguracja logowania"""
    level: str = "INFO"
    timestamp_format: str = "%Y-%m-%d %H:%M:%S"
    max_log_size: int = 10
    backup_count: int = 5

@dataclass
class BugReportingConfig:
    """Konfiguracja raportowania błędów"""
    generate_suggestions: bool = True
    max_output_length: int = 1000
    include_stacktrace: bool = True
    error_categories: list = field(default_factory=lambda: [
        "installation", "dependencies", "permissions",
        "syntax", "runtime", "network"
    ])

@dataclass
class ErrorAnalysisConfig:
    """Konfiguracja analizy błędów"""
    patterns: Dict[str, list] = field(default_factory=lambda: {
        "pip_install": [
            {"pattern": "permission denied", "suggestion": "Dodaj --user do pip install"},
            {"pattern": "could not find a version", "suggestion": "Sprawdź dostępne wersje pakietu"},
            {"pattern": "no matching distribution", "suggestion": "Użyj innej wersji Python lub pakietu"}
        ],
        "python_execution": [
            {"pattern": "modulenotfounderror", "suggestion": "Zainstaluj brakujące zależności"},
            {"pattern": "no such file or directory", "suggestion": "Sprawdź ścieżkę do pliku"},
            {"pattern": "syntax error", "suggestion": "Sprawdź składnię Python"}
        ],
        "general": [
            {"pattern": "command not found", "suggestion": "Zainstaluj brakujące narzędzie"},
            {"pattern": "network.*error", "suggestion": "Sprawdź połączenie internetowe"}
        ]
    })

@dataclass
class OptimizationConfig:
    """Konfiguracja optymalizacji"""
    use_docker_cache: bool = True
    parallel_execution: bool = False
    max_parallel_containers: int = 3
    fail_fast: bool = False

@dataclass
class GitHubConfig:
    """Konfiguracja GitHub"""
    token: Optional[str] = None
    rate_limit_delay: float = 1.0
    max_issues_per_session: int = 10
    issue_labels: list = field(default_factory=lambda: [
        "automated-testing", "readme-docker-tester"
    ])

@dataclass
class MakefileConfig:
    """Konfiguracja Makefile"""
    default_targets: list = field(default_factory=lambda: [
        "help", "install", "test", "lint", "build", "run", "clean"
    ])
    phony_targets: list = field(default_factory=lambda: [
        "help", "install", "test", "lint", "clean", "all"
    ])
    color_output: bool = True
    generate_help: bool = True
    validate_syntax: bool = True

@dataclass
class Config:
    """Główna konfiguracja aplikacji"""
    docker: DockerConfig = field(default_factory=DockerConfig)
    readme: ReadmeConfig = field(default_factory=ReadmeConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    bug_reporting: BugReportingConfig = field(default_factory=BugReportingConfig)
    error_analysis: ErrorAnalysisConfig = field(default_factory=ErrorAnalysisConfig)
    optimization: OptimizationConfig = field(default_factory=OptimizationConfig)
    github: GitHubConfig = field(default_factory=GitHubConfig)
    makefile: MakefileConfig = field(default_factory=MakefileConfig)

    # Profile specjalne
    profiles: Dict[str, Dict[str, Any]] = field(default_factory=lambda: {
        "quick": {
            "docker": {"command_timeout": 60, "memory_limit": 256},
            "optimization": {"fail_fast": True}
        },
        "thorough": {
            "docker": {"command_timeout": 900, "memory_limit": 1024},
            "bug_reporting": {"include_stacktrace": True},
            "optimization": {"parallel_execution": False}
        },
        "ci": {
            "docker": {"auto_cleanup": True, "command_timeout": 300},
            "logging": {"level": "WARNING"},
            "optimization": {"fail_fast": True, "use_docker_cache": True}
        }
    })

    @classmethod
    def load(cls, config_path: Optional[Union[str, Path]] = None) -> 'Config':
        """
        Załaduj konfigurację z pliku

        Args:
            config_path: Ścieżka do pliku konfiguracyjnego

        Returns:
            Obiekt konfiguracji
        """
        if config_path is None:
            return cls.load_default()

        config_path = Path(config_path)
        if not config_path.exists():
            logger.warning(f"Plik konfiguracyjny nie istnieje: {config_path}")
            return cls.load_default()

        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)

            logger.info(f"Załadowano konfigurację z: {config_path}")
            return cls._from_dict(data)

        except Exception as e:
            logger.error(f"Błąd ładowania konfiguracji z {config_path}: {e}")
            logger.info("Używam domyślnej konfiguracji")
            return cls.load_default()

    @classmethod
    def load_default(cls) -> 'Config':
        """Załaduj domyślną konfigurację"""
        config = cls()

        # Sprawdź zmienne środowiskowe
        config._load_from_env()

        logger.info("Załadowano domyślną konfigurację")
        return config

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> 'Config':
        """Utwórz konfigurację z słownika"""
        config = cls()

        # Mapowanie sekcji na dataclasses
        section_mapping = {
            'docker': DockerConfig,
            'readme': ReadmeConfig,
            'logging': LoggingConfig,
            'bug_reporting': BugReportingConfig,
            'error_analysis': ErrorAnalysisConfig,
            'optimization': OptimizationConfig,
            'github': GitHubConfig,
            'makefile': MakefileConfig
        }

        for section_name, section_class in section_mapping.items():
            if section_name in data:
                section_data = data[section_name]
                if isinstance(section_data, dict):
                    # Utwórz obiekt z dostępnych danych
                    setattr(config, section_name, section_class(**{
                        k: v for k, v in section_data.items()
                        if k in section_class.__dataclass_fields__
                    }))

        # Profile
        if 'profiles' in data:
            config.profiles.update(data['profiles'])

        return config

    def _load_from_env(self):
        """Załaduj ustawienia ze zmiennych środowiskowych"""
        # GitHub token
        github_token = os.getenv('GITHUB_TOKEN')
        if github_token:
            self.github.token = github_token

        # Docker settings
        python_version = os.getenv('PYTHON_VERSION')
        if python_version:
            self.docker.python_version = python_version

        # Logging level
        log_level = os.getenv('LOG_LEVEL')
        if log_level:
            self.logging.level = log_level.upper()

        # Timeouts
        command_timeout = os.getenv('COMMAND_TIMEOUT')
        if command_timeout:
            try:
                self.docker.command_timeout = int(command_timeout)
            except ValueError:
                logger.warning(f"Nieprawidłowy COMMAND_TIMEOUT: {command_timeout}")

    def apply_profile(self, profile_name: str):
        """
        Zastosuj profil konfiguracji

        Args:
            profile_name: Nazwa profilu do zastosowania
        """
        if profile_name not in self.profiles:
            logger.warning(f"Nieznany profil: {profile_name}")
            return

        profile_data = self.profiles[profile_name]
        logger.info(f"Stosowanie profilu: {profile_name}")

        # Zastosuj ustawienia profilu
        for section_name, section_updates in profile_data.items():
            if hasattr(self, section_name):
                section_obj = getattr(self, section_name)
                for key, value in section_updates.items():
                    if hasattr(section_obj, key):
                        setattr(section_obj, key, value)
                        logger.debug(f"Zaktualizowano {section_name}.{key} = {value}")

    def save(self, config_path: Union[str, Path]):
        """
        Zapisz konfigurację do pliku

        Args:
            config_path: Ścieżka do pliku wyjściowego
        """
        config_path = Path(config_path)
        config_path.parent.mkdir(parents=True, exist_ok=True)

        # Konwertuj do słownika
        data = asdict(self)

        try:
            with open(config_path, 'w', encoding='utf-8') as f:
                yaml.dump(data, f, default_flow_style=False,
                         allow_unicode=True, sort_keys=True)

            logger.info(f"Konfiguracja zapisana do: {config_path}")

        except Exception as e:
            logger.error(f"Błąd zapisu konfiguracji do {config_path}: {e}")
            raise

    def validate(self) -> list:
        """
        Waliduj konfigurację

        Returns:
            Lista błędów walidacji (pusta jeśli OK)
        """
        errors = []

        # Waliduj Docker config
        if self.docker.python_version not in ['3.8', '3.9', '3.10', '3.11', '3.12']:
            errors.append(f"Nieobsługiwana wersja Python: {self.docker.python_version}")

        if self.docker.command_timeout <= 0:
            errors.append("command_timeout musi być > 0")

        if self.docker.memory_limit <= 0:
            errors.append("memory_limit musi być > 0")

        # Waliduj logging config
        valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        if self.logging.level not in valid_levels:
            errors.append(f"Nieprawidłowy poziom logowania: {self.logging.level}")

        # Waliduj GitHub config
        if self.github.token and len(self.github.token) < 20:
            errors.append("GitHub token wydaje się nieprawidłowy (za krótki)")

        return errors

    def get_section(self, section_name: str) -> Any:
        """
        Pobierz sekcję konfiguracji

        Args:
            section_name: Nazwa sekcji

        Returns:
            Obiekt sekcji lub None
        """
        return getattr(self, section_name, None)

    def update_section(self, section_name: str, updates: Dict[str, Any]):
        """
        Zaktualizuj sekcję konfiguracji

        Args:
            section_name: Nazwa sekcji
            updates: Słownik z aktualizacjami
        """
        section = self.get_section(section_name)
        if section is None:
            logger.warning(f"Nieznana sekcja: {section_name}")
            return

        for key, value in updates.items():
            if hasattr(section, key):
                setattr(section, key, value)
                logger.debug(f"Zaktualizowano {section_name}.{key} = {value}")
            else:
                logger.warning(f"Nieznany klucz {key} w sekcji {section_name}")

    def to_dict(self) -> Dict[str, Any]:
        """Konwertuj konfigurację do słownika"""
        return asdict(self)

    def __str__(self) -> str:
        """String representation konfiguracji"""
        sections = []
        for section_name in ['docker', 'readme', 'logging', 'github', 'makefile']:
            section = getattr(self, section_name)
            sections.append(f"{section_name}: {type(section).__name__}")

        return f"Config({', '.join(sections)})"

def load_config_from_args(args) -> Config:
    """
    Załaduj konfigurację na podstawie argumentów CLI

    Args:
        args: Argumenty z argparse/click

    Returns:
        Obiekt konfiguracji
    """
    # Załaduj bazową konfigurację
    if hasattr(args, 'config') and args.config:
        config = Config.load(args.config)
    else:
        config = Config.load_default()

    # Zastosuj profil jeśli podany
    if hasattr(args, 'profile') and args.profile:
        config.apply_profile(args.profile)

    # Override z argumentów CLI
    if hasattr(args, 'verbose') and args.verbose:
        config.logging.level = 'DEBUG'

    if hasattr(args, 'python_version') and args.python_version:
        config.docker.python_version = args.python_version

    if hasattr(args, 'timeout') and args.timeout:
        config.docker.command_timeout = args.timeout

    if hasattr(args, 'github_token') and args.github_token:
        config.github.token = args.github_token

    return config

# Globalna instancja konfiguracji
_global_config: Optional[Config] = None

def get_config() -> Config:
    """Pobierz globalną instancję konfiguracji"""
    global _global_config
    if _global_config is None:
        _global_config = Config.load_default()
    return _global_config

def set_config(config: Config):
    """Ustaw globalną instancję konfiguracji"""
    global _global_config
    _global_config = config