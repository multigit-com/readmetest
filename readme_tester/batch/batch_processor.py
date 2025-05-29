"""
Procesor wsadowy do testowania wielu projektów z pliku git.urls.txt
"""

import asyncio
import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed

from rich.console import Console
from rich.progress import Progress, TaskID
from rich.table import Table
from rich.panel import Panel

from ..core.tester import ReadmeTester
from ..github.issue_creator import GitHubIssueCreator
from ..utils.logger import get_logger
from .url_parser import URLParser
from .aggregator import ResultsAggregator

console = Console()
logger = get_logger(__name__)

class BatchProcessor:
    """Główny procesor wsadowy dla testowania wielu projektów"""

    def __init__(self,
                 work_dir: str = "./batch_tests",
                 python_version: str = "3.9",
                 timeout: int = 300,
                 max_workers: int = 3,
                 create_github_issues: bool = False,
                 github_token: Optional[str] = None,
                 verbose: bool = False):

        self.work_dir = Path(work_dir)
        self.python_version = python_version
        self.timeout = timeout
        self.max_workers = max_workers
        self.create_github_issues = create_github_issues
        self.github_token = github_token
        self.verbose = verbose

        # Utwórz katalogi
        self.work_dir.mkdir(exist_ok=True)
        self.results_dir = self.work_dir / "results"
        self.results_dir.mkdir(exist_ok=True)

        # Inicjalizuj komponenty
        self.url_parser = URLParser()
        self.aggregator = ResultsAggregator()

        if self.create_github_issues and self.github_token:
            self.issue_creator = GitHubIssueCreator(self.github_token)
        else:
            self.issue_creator = None

        # Timestamp dla tej sesji
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.session_dir = self.results_dir / f"batch_{self.session_id}"
        self.session_dir.mkdir(exist_ok=True)

        logger.info(f"Batch processor zainicjalizowany: {self.session_dir}")

    def process_from_file(self, urls_file: Path) -> Dict[str, Any]:
        """Przetwórz projekty z pliku git.urls.txt"""
        console.print(f"[bold blue]🔄 Batch Processing Session: {self.session_id}[/bold blue]")

        # Parsuj URLs z pliku
        try:
            projects = self.url_parser.parse_file(urls_file)
            console.print(f"📋 Znaleziono {len(projects)} projektów do testowania")
        except Exception as e:
            logger.error(f"Błąd parsowania pliku URL: {e}")
            raise

        # Wykonaj testy
        results = self._execute_batch_tests(projects)

        # Agreguj wyniki
        summary = self.aggregator.aggregate_results(results)

        # Zapisz wyniki
        self._save_batch_results(results, summary)

        # Utwórz GitHub issues jeśli włączone
        if self.create_github_issues and self.issue_creator:
            self._create_github_issues(results)

        # Wyświetl podsumowanie
        self._display_batch_summary(summary)

        return {
            'session_id': self.session_id,
            'results': results,
            'summary': summary,
            'session_dir': str(self.session_dir)
        }

    def _execute_batch_tests(self, projects: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Wykonaj testy dla wszystkich projektów"""
        results = []

        with Progress(console=console) as progress:
            # Główny task
            main_task = progress.add_task(
                f"[green]Testowanie {len(projects)} projektów...",
                total=len(projects)
            )

            if self.max_workers == 1:
                # Sekwencyjne przetwarzanie
                for i, project in enumerate(projects):
                    progress.update(main_task, description=f"[green]Testowanie: {project['name']}")
                    result = self._test_single_project(project)
                    results.append(result)
                    progress.advance(main_task)
            else:
                # Równoległe przetwarzanie
                with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                    # Utwórz zadania
                    future_to_project = {
                        executor.submit(self._test_single_project, project): project
                        for project in projects
                    }

                    # Przetwarzaj wyniki w miarę ukończenia
                    for future in as_completed(future_to_project):
                        project = future_to_project[future]
                        try:
                            result = future.result()
                            results.append(result)

                            status = "✅" if result['status'] == 'success' else "❌"
                            progress.update(
                                main_task,
                                description=f"[green]{status} {project['name']} ukończony"
                            )

                        except Exception as e:
                            logger.error(f"Błąd testowania {project['name']}: {e}")
                            results.append({
                                'project': project,
                                'status': 'error',
                                'error': str(e),
                                'timestamp': datetime.now().isoformat()
                            })

                        progress.advance(main_task)

        return results

    def _test_single_project(self, project: Dict[str, Any]) -> Dict[str, Any]:
        """Testuj pojedynczy projekt"""
        start_time = datetime.now()

        try:
            logger.info(f"Rozpoczynam test projektu: {project['name']}")

            # Utwórz tester dla tego projektu
            project_work_dir = self.session_dir / f"project_{project['name']}"
            project_work_dir.mkdir(exist_ok=True)

            tester = ReadmeTester(
                work_dir=str(project_work_dir),
                python_version=self.python_version,
                timeout=self.timeout,
                cleanup=True,  # Zawsze czyść po każdym projekcie
                verbose=self.verbose
            )

            # Wykonaj test
            project_path = tester.clone_project(project['url'])
            commands = tester.parse_readme(project_path)
            tester.build_docker_image(project_path)
            test_results = tester.run_tests(project_path, commands)

            # Wyczyść zasoby
            tester.cleanup()

            execution_time = (datetime.now() - start_time).total_seconds()

            # Przygotuj wynik
            result = {
                'project': project,
                'status': 'success' if not test_results['failed_commands'] else 'failed',
                'test_results': test_results,
                'execution_time': execution_time,
                'timestamp': start_time.isoformat(),
                'session_id': self.session_id
            }

            logger.info(f"Test zakończony: {project['name']} - {result['status']}")
            return result

        except Exception as e:
            execution_time = (datetime.now() - start_time).total_seconds()
            logger.error(f"Błąd podczas testowania {project['name']}: {e}")

            return {
                'project': project,
                'status': 'error',
                'error': str(e),
                'execution_time': execution_time,
                'timestamp': start_time.isoformat(),
                'session_id': self.session_id
            }

    def _save_batch_results(self, results: List[Dict], summary: Dict):
        """Zapisz wyniki batch processing"""

        # Główny plik wyników
        results_file = self.session_dir / "batch_results.json"
        with open(results_file, 'w', encoding='utf-8') as f:
            json.dump({
                'session_id': self.session_id,
                'timestamp': datetime.now().isoformat(),
                'summary': summary,
                'results': results
            }, f, indent=2, ensure_ascii=False)

        # Osobne pliki dla każdego projektu
        for result in results:
            project_name = result['project']['name']
            project_file = self.session_dir / f"{project_name}_result.json"

            with open(project_file, 'w', encoding='utf-8') as f:
                json.dump(result, f, indent=2, ensure_ascii=False)

        # CSV summary dla łatwego przeglądania
        self._save_csv_summary(results)

        logger.info(f"Wyniki zapisane w: {self.session_dir}")

    def _save_csv_summary(self, results: List[Dict]):
        """Zapisz podsumowanie w formacie CSV"""
        import csv

        csv_file = self.session_dir / "summary.csv"

        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)

            # Nagłówki
            writer.writerow([
                'Project Name', 'URL', 'Status', 'Total Commands',
                'Successful', 'Failed', 'Execution Time (s)', 'Timestamp'
            ])

            # Dane
            for result in results:
                project = result['project']

                if result['status'] == 'error':
                    writer.writerow([
                        project['name'], project['url'], 'ERROR',
                        'N/A', 'N/A', 'N/A',
                        result.get('execution_time', 0),
                        result['timestamp']
                    ])
                else:
                    test_results = result['test_results']
                    writer.writerow([
                        project['name'], project['url'], result['status'],
                        test_results['total_commands'],
                        len(test_results['successful_commands']),
                        len(test_results['failed_commands']),
                        result['execution_time'],
                        result['timestamp']
                    ])

    def _create_github_issues(self, results: List[Dict]):
        """Utwórz GitHub issues dla projektów z błędami"""
        if not self.issue_creator:
            return

        console.print("\n[yellow]🐙 Tworzenie GitHub issues...[/yellow]")

        for result in results:
            if result['status'] in ['failed', 'error']:
                try:
                    issue_url = self.issue_creator.create_issue_for_project(result)
                    if issue_url:
                        console.print(f"✅ Issue utworzony: {issue_url}")
                        # Dodaj URL issue do rezultatu
                        result['github_issue_url'] = issue_url
                except Exception as e:
                    logger.error(f"Błąd tworzenia issue dla {result['project']['name']}: {e}")

    def _display_batch_summary(self, summary: Dict):
        """Wyświetl podsumowanie batch processing"""
        console.print("\n" + "="*80)
        console.print("[bold blue]📊 PODSUMOWANIE BATCH PROCESSING[/bold blue]")
        console.print("="*80)

        # Tabela głównych statystyk
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("Metryka", style="cyan")
        table.add_column("Wartość", style="green")

        table.add_row("Sesja ID", self.session_id)
        table.add_row("Wszystkie projekty", str(summary['total_projects']))
        table.add_row("Pomyślne", str(summary['successful_projects']))
        table.add_row("Z błędami", str(summary['failed_projects']))
        table.add_row("Błędy systemowe", str(summary['error_projects']))
        table.add_row("Całkowity czas", f"{summary['total_execution_time']:.2f}s")
        table.add_row("Średni czas/projekt", f"{summary['avg_execution_time']:.2f}s")

        console.print(table)

        # Lista projektów z błędami
        if summary['failed_projects'] > 0:
            console.print(f"\n[red]❌ PROJEKTY Z BŁĘDAMI ({summary['failed_projects']}):[/red]")

            for project_name in summary['failed_project_names']:
                console.print(f"  • {project_name}")

        # Lokalizacja wyników
        console.print(f"\n[yellow]📁 Wyniki zapisane w: {self.session_dir}[/yellow]")
        console.print(f"[yellow]📋 Podsumowanie CSV: {self.session_dir}/summary.csv[/yellow]")

        if self.create_github_issues:
            console.print(f"[yellow]🐙 GitHub issues utworzone dla projektów z błędami[/yellow]")

    def cleanup_old_sessions(self, keep_days: int = 7):
        """Usuń stare sesje batch processing"""
        cutoff_date = datetime.now().timestamp() - (keep_days * 24 * 3600)

        for session_dir in self.results_dir.glob("batch_*"):
            if session_dir.is_dir():
                try:
                    session_date = datetime.strptime(
                        session_dir.name.replace("batch_", ""),
                        "%Y%m%d_%H%M%S"
                    ).timestamp()

                    if session_date < cutoff_date:
                        import shutil
                        shutil.rmtree(session_dir)
                        logger.info(f"Usunięto starą sesję: {session_dir}")

                except (ValueError, OSError) as e:
                    logger.warning(f"Nie można usunąć {session_dir}: {e}")

    def get_session_results(self, session_id: str) -> Optional[Dict]:
        """Pobierz wyniki konkretnej sesji"""
        session_dir = self.results_dir / f"batch_{session_id}"
        results_file = session_dir / "batch_results.json"

        if results_file.exists():
            with open(results_file, 'r', encoding='utf-8') as f:
                return json.load(f)

        return None