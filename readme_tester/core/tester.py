"""
Główna klasa ReadmeTester - zaktualizowana z integracją nowych modułów
"""

import os
import shutil
import tempfile
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional

from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from ..utils.logger import get_logger, LogContext
from ..config import get_config
from ..exceptions import (
    ReadmeTesterError, DockerError, GitError, ReadmeError,
    handle_docker_error, handle_git_error
)
from .docker_manager import DockerManager
from .git_manager import GitManager
from .readme_parser import ReadmeParser

console = Console()
logger = get_logger(__name__)

class ReadmeTester:
    """Główna klasa do testowania projektów Python w Docker"""

    def __init__(self,
                 work_dir: str = "./test_projects",
                 python_version: str = None,
                 timeout: int = None,
                 cleanup: bool = True,
                 verbose: bool = False,
                 config = None):

        # Użyj konfiguracji
        self.config = config or get_config()

        # Override z parametrów
        self.work_dir = Path(work_dir)
        self.python_version = python_version or self.config.docker.python_version
        self.timeout = timeout or self.config.docker.command_timeout
        self.cleanup_enabled = cleanup
        self.verbose = verbose

        # Utwórz katalogi
        self.work_dir.mkdir(exist_ok=True)
        self.bugs_dir = self.work_dir / "bugs"
        self.bugs_dir.mkdir(exist_ok=True)

        # Plik logów dla tej instancji
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.log_file = self.work_dir / f"test_log_{timestamp}.txt"
        self.start_time = datetime.now()

        # Inicjalizuj managery
        self.docker_manager = DockerManager(self.python_version)
        self.git_manager = GitManager()
        self.readme_parser = ReadmeParser()

        # Stan testowania
        self.current_project = None
        self.test_results = {}

        logger.info(f"ReadmeTester zainicjalizowany: {self.work_dir}")
        self.log(f"Konfiguracja: Python {self.python_version}, timeout {self.timeout}s")

    def log(self, message: str, level: str = "INFO"):
        """Zapisz wiadomość do loga"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] {level}: {message}\n"

        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(log_entry)
        except Exception as e:
            logger.warning(f"Nie można zapisać do loga: {e}")

        if self.verbose:
            console.print(f"[dim]{log_entry.strip()}[/dim]")

    @handle_git_error
    def clone_project(self, github_url: str) -> Path:
        """Sklonuj projekt z GitHub"""
        with LogContext(logger, f"Klonowanie projektu: {github_url}"):

            # Wyciągnij nazwę repo
            repo_name = github_url.strip('/').split('/')[-1].replace('.git', '')
            project_path = self.work_dir / repo_name

            # Usuń istniejący katalog jeśli istnieje
            if project_path.exists():
                shutil.rmtree(project_path)
                self.log(f"Usunięto istniejący katalog: {project_path}")

            # Klonuj używając GitManager
            cloned_path = self.git_manager.clone_repository(github_url, project_path)
            self.current_project = {
                'name': repo_name,
                'url': github_url,
                'path': cloned_path
            }

            self.log(f"Projekt sklonowany: {cloned_path}")
            return cloned_path

    def parse_readme(self, project_path: Path) -> List[Dict[str, Any]]:
        """Przeanalizuj README i wyciągnij komendy"""
        with LogContext(logger, "Parsowanie README"):

            try:
                commands = self.readme_parser.parse_readme(project_path)
                self.log(f"Znaleziono {len(commands)} komend w README")
                return commands

            except Exception as e:
                self.log(f"Błąd parsowania README: {e}", "ERROR")
                raise ReadmeError(f"Nie można sparsować README: {e}")

    @handle_docker_error
    def build_docker_image(self, project_path: Path) -> str:
        """Zbuduj obraz Docker z projektem"""
        with LogContext(logger, "Budowanie obrazu Docker"):

            try:
                image_name = self.docker_manager.build_image_with_makefile(project_path)
                self.log(f"Obraz Docker zbudowany: {image_name}")
                return image_name

            except Exception as e:
                self.log(f"Błąd budowania obrazu: {e}", "ERROR")
                raise DockerError(f"Nie można zbudować obrazu Docker: {e}")

    def run_tests(self, project_path: Path, commands: List[Dict]) -> Dict[str, Any]:
        """Wykonaj testy komend w kontenerze Docker"""
        with LogContext(logger, f"Wykonywanie testów ({len(commands)} komend)"):

            results = {
                'project_path': str(project_path),
                'total_commands': len(commands),
                'successful_commands': [],
                'failed_commands': [],
                'skipped_commands': [],
                'execution_time': 0,
                'start_time': datetime.now().isoformat()
            }

            start_time = datetime.now()

            try:
                # Utwórz i uruchom kontener
                container = self.docker_manager.create_container(
                    self.docker_manager.image_name,
                    volumes={str(project_path): {"bind": "/app", "mode": "rw"}}
                )

                self.log(f"Kontener uruchomiony: {container.short_id}")

                # Wykonaj każdą komendę
                for i, cmd_info in enumerate(commands):
                    command = cmd_info['command']

                    with LogContext(logger, f"Komenda {i+1}/{len(commands)}: {command}",
                                  level=logger.DEBUG if self.verbose else logger.INFO):

                        try:
                            # Wykonaj komendę
                            exec_result = self.docker_manager.exec_command(command, self.timeout)

                            if exec_result['success']:
                                results['successful_commands'].append({
                                    'command': command,
                                    'output': exec_result['output'],
                                    'index': i,
                                    'execution_time': exec_result.get('execution_time', 0)
                                })
                                self.log(f"✅ Komenda wykonana: {command}")
                            else:
                                error_info = {
                                    'command': command,
                                    'exit_code': exec_result['exit_code'],
                                    'output': exec_result['output'],
                                    'index': i,
                                    'original_line': cmd_info.get('original', command)
                                }
                                results['failed_commands'].append(error_info)
                                self.log(f"❌ Komenda nie powiodła się: {command}")

                                # Zapisz błąd do osobnego pliku
                                self._save_bug_report(error_info, i)

                        except Exception as e:
                            error_info = {
                                'command': command,
                                'error': str(e),
                                'index': i,
                                'original_line': cmd_info.get('original', command)
                            }
                            results['failed_commands'].append(error_info)
                            self.log(f"💥 Wyjątek: {command} - {e}", "ERROR")
                            self._save_bug_report(error_info, i)

            except Exception as e:
                self.log(f"Krytyczny błąd testowania: {e}", "ERROR")
                raise DockerError(f"Błąd podczas testowania: {e}")

            finally:
                results['execution_time'] = (datetime.now() - start_time).total_seconds()
                results['end_time'] = datetime.now().isoformat()

            self.test_results = results
            return results

    def _save_bug_report(self, error_info: Dict, index: int):
        """Zapisz raport błędu do osobnego pliku"""
        try:
            bug_filename = f"bug_{index:03d}_{datetime.now().strftime('%H%M%S')}.json"
            bug_path = self.bugs_dir / bug_filename

            bug_report = {
                'timestamp': datetime.now().isoformat(),
                'project': self.current_project,
                'command': error_info['command'],
                'error_details': error_info,
                'suggested_fixes': self._suggest_fixes(error_info),
                'environment': {
                    'python_version': self.python_version,
                    'docker_image': self.docker_manager.image_name,
                    'timeout': self.timeout
                }
            }

            import json
            with open(bug_path, 'w', encoding='utf-8') as f:
                json.dump(bug_report, f, indent=2, ensure_ascii=False)

            self.log(f"Raport błędu zapisany: {bug_path}")

        except Exception as e:
            logger.warning(f"Nie można zapisać raportu błędu: {e}")

    def _suggest_fixes(self, error_info: Dict) -> List[str]:
        """Zasugeruj możliwe rozwiązania na podstawie błędu"""
        suggestions = []
        command = error_info['command'].lower()
        output = error_info.get('output', '').lower()

        # Użyj konfiguracji do analizy błędów
        error_patterns = self.config.error_analysis.patterns

        # Analizuj według wzorców z konfiguracji
        for category, patterns in error_patterns.items():
            for pattern_info in patterns:
                pattern = pattern_info['pattern'].lower()
                if pattern in output or pattern in command:
                    suggestions.append(pattern_info['suggestion'])

        if not suggestions:
            suggestions.extend([
                "Sprawdź logi kontekstowe w pliku raportu",
                "Zweryfikuj składnię i dostępność komend",
                "Upewnij się że wszystkie zależności są zainstalowane"
            ])

        return list(set(suggestions))  # Usuń duplikaty

    def display_results(self, results: Dict):
        """Wyświetl podsumowanie wyników z kolorami"""
        console.print("\n" + "="*60)
        console.print("[bold blue]📊 PODSUMOWANIE TESTÓW[/bold blue]")
        console.print("="*60)

        # Tabela głównych metryk
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("Metryka", style="cyan")
        table.add_column("Wartość", style="green")

        table.add_row("Projekt", self.current_project['name'] if self.current_project else 'N/A')
        table.add_row("Wszystkie komendy", str(results['total_commands']))
        table.add_row("Wykonane pomyślnie", str(len(results['successful_commands'])))
        table.add_row("Zakończone błędem", str(len(results['failed_commands'])))
        table.add_row("Czas wykonania", f"{results['execution_time']:.2f}s")

        # Wskaźnik sukcesu
        if results['total_commands'] > 0:
            success_rate = (len(results['successful_commands']) / results['total_commands']) * 100
            table.add_row("Wskaźnik sukcesu", f"{success_rate:.1f}%")

        console.print(table)

        # Szczegóły błędów jeśli są
        if results['failed_commands']:
            console.print(f"\n[red]❌ KOMENDY Z BŁĘDAMI ({len(results['failed_commands'])}):[/red]")

            for i, cmd in enumerate(results['failed_commands'][:5], 1):  # Max 5 błędów
                panel_content = f"[bold]Komenda:[/bold] {cmd['command']}\n"

                if 'exit_code' in cmd:
                    panel_content += f"[bold]Kod wyjścia:[/bold] {cmd['exit_code']}\n"

                if 'output' in cmd:
                    output_preview = cmd['output'][:200]
                    if len(cmd['output']) > 200:
                        output_preview += "..."
                    panel_content += f"[bold]Output:[/bold]\n{output_preview}"

                console.print(Panel(panel_content, title=f"Błąd #{i}", border_style="red"))

            if len(results['failed_commands']) > 5:
                console.print(f"[yellow]... i {len(results['failed_commands']) - 5} więcej błędów[/yellow]")

        # Informacje o plikach
        console.print(f"\n[yellow]📁 Pliki wyników:[/yellow]")
        console.print(f"  • Logi: {self.log_file}")
        console.print(f"  • Raporty błędów: {self.bugs_dir}")

        if results['failed_commands']:
            console.print(f"  • {len(results['failed_commands'])} raportów błędów w {self.bugs_dir}")

    def cleanup(self):
        """Wyczyść zasoby"""
        try:
            if self.cleanup_enabled:
                with LogContext(logger, "Czyszczenie zasobów"):
                    self.docker_manager.cleanup()
                    self.log("Zasoby Docker wyczyszczone")
            else:
                self.log("Czyszczenie wyłączone - zasoby pozostawione")
        except Exception as e:
            logger.warning(f"Błąd czyszczenia zasobów: {e}")

    def get_test_summary(self) -> Dict[str, Any]:
        """Zwróć podsumowanie ostatniego testu"""
        if not self.test_results:
            return {}

        results = self.test_results
        return {
            'project': self.current_project,
            'success': len(results['failed_commands']) == 0,
            'total_commands': results['total_commands'],
            'successful_commands': len(results['successful_commands']),
            'failed_commands': len(results['failed_commands']),
            'execution_time': results['execution_time'],
            'success_rate': (len(results['successful_commands']) / max(results['total_commands'], 1)) * 100,
            'log_file': str(self.log_file),
            'bugs_dir': str(self.bugs_dir)
        }

    def run_full_test(self, github_url: str) -> Dict[str, Any]:
        """Wykonaj pełny test projektu (wrapper method)"""
        with LogContext(logger, f"Pełny test projektu: {github_url}"):
            try:
                # 1. Sklonuj projekt
                project_path = self.clone_project(github_url)

                # 2. Parsuj README
                commands = self.parse_readme(project_path)

                # 3. Zbuduj obraz Docker
                self.build_docker_image(project_path)

                # 4. Wykonaj testy
                results = self.run_tests(project_path, commands)

                # 5. Zwróć podsumowanie
                return self.get_test_summary()

            except Exception as e:
                self.log(f"Błąd pełnego testu: {e}", "ERROR")
                raise
            finally:
                self.cleanup()

    def validate_environment(self) -> Dict[str, bool]:
        """Sprawdź czy środowisko jest gotowe do testowania"""
        validation = {
            'docker_available': False,
            'docker_running': False,
            'work_dir_writable': False,
            'config_valid': False
        }

        try:
            # Sprawdź Docker
            import docker
            client = docker.from_env()
            client.ping()
            validation['docker_available'] = True
            validation['docker_running'] = True
        except Exception as e:
            logger.warning(f"Docker niedostępny: {e}")

        # Sprawdź katalog roboczy
        try:
            test_file = self.work_dir / ".write_test"
            test_file.write_text("test")
            test_file.unlink()
            validation['work_dir_writable'] = True
        except Exception as e:
            logger.warning(f"Katalog roboczy nie do zapisu: {e}")

        # Sprawdź konfigurację
        try:
            config_errors = self.config.validate()
            validation['config_valid'] = len(config_errors) == 0
            if config_errors:
                logger.warning(f"Błędy konfiguracji: {config_errors}")
        except Exception as e:
            logger.warning(f"Błąd walidacji konfiguracji: {e}")

        return validation

    def __enter__(self):
        """Context manager entry"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.cleanup()
        return False  # Nie suppress exceptions