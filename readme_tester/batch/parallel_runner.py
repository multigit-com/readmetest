"""
Parallel runner dla batch processing - równoległe wykonywanie testów
"""

import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, as_completed
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional, Callable
from queue import Queue, Empty

from ..utils.logger import get_logger, LogContext
from ..exceptions import ParallelExecutionError, TimeoutError
from ..core.tester import ReadmeTester

logger = get_logger(__name__)

class ParallelRunner:
    """Runner do równoległego wykonywania testów projektów"""

    def __init__(self,
                 max_workers: int = 3,
                 timeout_per_project: int = 600,
                 use_processes: bool = False,
                 resource_limit: Optional[Dict[str, Any]] = None):

        self.max_workers = max_workers
        self.timeout_per_project = timeout_per_project
        self.use_processes = use_processes
        self.resource_limit = resource_limit or {}

        # Kolejka zadań i wyników
        self.task_queue = Queue()
        self.result_queue = Queue()

        # Monitoring
        self.active_tasks = {}
        self.completed_tasks = 0
        self.failed_tasks = 0
        self.start_time = None

        # Resource monitoring
        self.resource_monitor = ResourceMonitor() if resource_limit else None

        logger.info(f"ParallelRunner zainicjalizowany: {max_workers} workers, "
                   f"{'processes' if use_processes else 'threads'}")

    def run_parallel(self,
                    projects: List[Dict[str, Any]],
                    test_function: Callable,
                    progress_callback: Optional[Callable] = None) -> List[Dict[str, Any]]:
        """
        Uruchom testy równolegle dla listy projektów

        Args:
            projects: Lista projektów do testowania
            test_function: Funkcja testująca pojedynczy projekt
            progress_callback: Callback do raportowania postępu

        Returns:
            Lista wyników testów
        """
        with LogContext(logger, f"Równoległe wykonywanie {len(projects)} projektów"):

            self.start_time = datetime.now()
            self.completed_tasks = 0
            self.failed_tasks = 0

            try:
                if self.use_processes:
                    return self._run_with_processes(projects, test_function, progress_callback)
                else:
                    return self._run_with_threads(projects, test_function, progress_callback)

            except Exception as e:
                logger.error(f"Błąd równoległego wykonywania: {e}")
                raise ParallelExecutionError(f"Równoległe wykonywanie nie powiodło się: {e}")

    def _run_with_threads(self,
                         projects: List[Dict[str, Any]],
                         test_function: Callable,
                         progress_callback: Optional[Callable] = None) -> List[Dict[str, Any]]:
        """Uruchom testy używając ThreadPoolExecutor"""

        results = []

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit wszystkie zadania
            future_to_project = {}

            for project in projects:
                future = executor.submit(
                    self._execute_with_monitoring,
                    test_function,
                    project
                )
                future_to_project[future] = project

            # Zbieraj wyniki w miarę ukończenia
            for future in as_completed(future_to_project, timeout=self.timeout_per_project * len(projects)):
                project = future_to_project[future]

                try:
                    result = future.result(timeout=self.timeout_per_project)
                    results.append(result)
                    self.completed_tasks += 1

                    if progress_callback:
                        progress_callback(self.completed_tasks, len(projects), result)

                except Exception as e:
                    self.failed_tasks += 1
                    error_result = {
                        'project': project,
                        'status': 'error',
                        'error': str(e),
                        'execution_time': 0,
                        'timestamp': datetime.now().isoformat()
                    }
                    results.append(error_result)
                    logger.error(f"Błąd testowania {project['name']}: {e}")

                    if progress_callback:
                        progress_callback(self.completed_tasks + self.failed_tasks, len(projects), error_result)

        return results

    def _run_with_processes(self,
                           projects: List[Dict[str, Any]],
                           test_function: Callable,
                           progress_callback: Optional[Callable] = None) -> List[Dict[str, Any]]:
        """Uruchom testy używając ProcessPoolExecutor"""

        results = []

        with ProcessPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit zadania
            future_to_project = {}

            for project in projects:
                future = executor.submit(
                    self._execute_project_in_process,
                    project
                )
                future_to_project[future] = project

            # Zbieraj wyniki
            for future in as_completed(future_to_project):
                project = future_to_project[future]

                try:
                    result = future.result(timeout=self.timeout_per_project)
                    results.append(result)
                    self.completed_tasks += 1

                    if progress_callback:
                        progress_callback(self.completed_tasks, len(projects), result)

                except Exception as e:
                    self.failed_tasks += 1
                    error_result = {
                        'project': project,
                        'status': 'error',
                        'error': str(e),
                        'execution_time': 0,
                        'timestamp': datetime.now().isoformat()
                    }
                    results.append(error_result)
                    logger.error(f"Błąd testowania {project['name']}: {e}")

        return results

    def _execute_with_monitoring(self, test_function: Callable, project: Dict[str, Any]) -> Dict[str, Any]:
        """Wykonaj test z monitoringiem zasobów"""

        project_name = project['name']
        thread_id = threading.current_thread().ident

        # Rejestruj aktywne zadanie
        self.active_tasks[thread_id] = {
            'project': project_name,
            'start_time': datetime.now(),
            'status': 'running'
        }

        try:
            # Monitor zasobów jeśli włączony
            if self.resource_monitor:
                self.resource_monitor.start_monitoring(project_name)

            # Wykonaj test z timeout
            result = self._execute_with_timeout(test_function, project, self.timeout_per_project)

            # Aktualizuj status
            self.active_tasks[thread_id]['status'] = 'completed'

            # Dodaj informacje o monitoringu
            if self.resource_monitor:
                resource_stats = self.resource_monitor.stop_monitoring(project_name)
                result['resource_usage'] = resource_stats

            return result

        except Exception as e:
            self.active_tasks[thread_id]['status'] = 'failed'
            logger.error(f"Błąd wykonywania {project_name}: {e}")
            raise

        finally:
            # Wyczyść aktywne zadanie
            if thread_id in self.active_tasks:
                del self.active_tasks[thread_id]

    def _execute_with_timeout(self, test_function: Callable, project: Dict[str, Any], timeout: int) -> Dict[str, Any]:
        """Wykonaj funkcję testową z timeout"""

        import signal

        def timeout_handler(signum, frame):
            raise TimeoutError(f"Test przekroczył timeout {timeout}s")

        # Ustaw timeout handler (tylko na Unix)
        old_handler = None
        try:
            if hasattr(signal, 'SIGALRM'):
                old_handler = signal.signal(signal.SIGALRM, timeout_handler)
                signal.alarm(timeout)

            # Wykonaj test
            result = test_function(project)

            return result

        except TimeoutError:
            raise TimeoutError(f"Test projektu {project['name']} przekroczył timeout {timeout}s")

        finally:
            # Wyczyść timeout
            if hasattr(signal, 'SIGALRM'):
                signal.alarm(0)
                if old_handler:
                    signal.signal(signal.SIGALRM, old_handler)

    def _execute_project_in_process(self, project: Dict[str, Any]) -> Dict[str, Any]:
        """Wykonaj test projektu w osobnym procesie"""

        try:
            # W procesie - utwórz nowy tester
            tester = ReadmeTester(
                work_dir=f"./test_projects/parallel_{project['name']}",
                cleanup=True,
                verbose=False
            )

            # Wykonaj pełny test
            result = tester.run_full_test(project['url'])

            return result

        except Exception as e:
            return {
                'project': project,
                'status': 'error',
                'error': str(e),
                'execution_time': 0,
                'timestamp': datetime.now().isoformat()
            }

    def get_progress_stats(self) -> Dict[str, Any]:
        """Zwróć statystyki postępu"""

        current_time = datetime.now()
        elapsed_time = (current_time - self.start_time).total_seconds() if self.start_time else 0

        total_tasks = self.completed_tasks + self.failed_tasks + len(self.active_tasks)

        return {
            'completed_tasks': self.completed_tasks,
            'failed_tasks': self.failed_tasks,
            'active_tasks': len(self.active_tasks),
            'total_tasks': total_tasks,
            'elapsed_time': elapsed_time,
            'completion_rate': (self.completed_tasks + self.failed_tasks) / max(total_tasks, 1) * 100,
            'avg_time_per_task': elapsed_time / max(self.completed_tasks + self.failed_tasks, 1),
            'active_task_details': list(self.active_tasks.values())
        }

    def cancel_all_tasks(self):
        """Anuluj wszystkie aktywne zadania"""
        logger.warning("Anulowanie wszystkich aktywnych zadań")

        # Mark wszystkie aktywne jako cancelled
        for task_info in self.active_tasks.values():
            task_info['status'] = 'cancelled'

class ResourceMonitor:
    """Monitor zasobów systemowych podczas testów"""

    def __init__(self):
        self.monitoring_data = {}
        self.monitoring_active = {}

    def start_monitoring(self, project_name: str):
        """Rozpocznij monitoring dla projektu"""

        self.monitoring_data[project_name] = {
            'start_time': datetime.now(),
            'cpu_samples': [],
            'memory_samples': [],
            'disk_samples': []
        }
        self.monitoring_active[project_name] = True

        # Uruchom monitoring w tle
        threading.Thread(
            target=self._monitor_resources,
            args=(project_name,),
            daemon=True
        ).start()

    def stop_monitoring(self, project_name: str) -> Dict[str, Any]:
        """Zatrzymaj monitoring i zwróć statystyki"""

        self.monitoring_active[project_name] = False

        if project_name not in self.monitoring_data:
            return {}

        data = self.monitoring_data[project_name]
        duration = (datetime.now() - data['start_time']).total_seconds()

        stats = {
            'duration': duration,
            'peak_cpu_percent': max(data['cpu_samples']) if data['cpu_samples'] else 0,
            'avg_cpu_percent': sum(data['cpu_samples']) / len(data['cpu_samples']) if data['cpu_samples'] else 0,
            'peak_memory_mb': max(data['memory_samples']) if data['memory_samples'] else 0,
            'avg_memory_mb': sum(data['memory_samples']) / len(data['memory_samples']) if data['memory_samples'] else 0,
            'samples_count': len(data['cpu_samples'])
        }

        # Wyczyść dane
        del self.monitoring_data[project_name]

        return stats

    def _monitor_resources(self, project_name: str):
        """Monitor zasobów w tle"""

        try:
            import psutil
        except ImportError:
            logger.warning("psutil nie jest dostępny - monitoring zasobów wyłączony")
            return

        while self.monitoring_active.get(project_name, False):
            try:
                # CPU
                cpu_percent = psutil.cpu_percent(interval=1)
                self.monitoring_data[project_name]['cpu_samples'].append(cpu_percent)

                # Memory
                memory = psutil.virtual_memory()
                memory_mb = memory.used / (1024 * 1024)
                self.monitoring_data[project_name]['memory_samples'].append(memory_mb)

                # Disk (opcjonalnie)
                disk = psutil.disk_usage('/')
                disk_percent = disk.percent
                self.monitoring_data[project_name]['disk_samples'].append(disk_percent)

                time.sleep(2)  # Sample co 2 sekundy

            except Exception as e:
                logger.warning(f"Błąd monitoringu zasobów: {e}")
                break

class ProgressReporter:
    """Reporter postępu dla parallel execution"""

    def __init__(self, console=None):
        from rich.console import Console
        from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn

        self.console = console or Console()
        self.progress = None
        self.task_id = None

    def start_progress(self, total_projects: int):
        """Rozpocznij wyświetlanie postępu"""

        self.progress = Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeElapsedColumn(),
            console=self.console
        )

        self.progress.start()
        self.task_id = self.progress.add_task(
            "Przetwarzanie projektów...",
            total=total_projects
        )

    def update_progress(self, completed: int, total: int, last_result: Dict[str, Any]):
        """Aktualizuj postęp"""

        if self.progress and self.task_id is not None:
            project_name = last_result['project']['name']
            status = "✅" if last_result['status'] == 'success' else "❌"

            self.progress.update(
                self.task_id,
                completed=completed,
                description=f"[green]{status} {project_name}[/green] ({completed}/{total})"
            )

    def finish_progress(self):
        """Zakończ wyświetlanie postępu"""

        if self.progress:
            self.progress.stop()

class ParallelBatchProcessor:
    """Procesor wsadowy z obsługą równoległości"""

    def __init__(self,
                 max_workers: int = 3,
                 use_processes: bool = False,
                 timeout_per_project: int = 600,
                 show_progress: bool = True):

        self.parallel_runner = ParallelRunner(
            max_workers=max_workers,
            use_processes=use_processes,
            timeout_per_project=timeout_per_project
        )

        self.progress_reporter = ProgressReporter() if show_progress else None

    def process_projects_parallel(self, projects: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Przetwórz projekty równolegle"""

        def test_single_project(project: Dict[str, Any]) -> Dict[str, Any]:
            """Funkcja testująca pojedynczy projekt"""

            try:
                tester = ReadmeTester(
                    work_dir=f"./parallel_tests/{project['name']}",
                    cleanup=True,
                    verbose=False
                )

                return tester.run_full_test(project['url'])

            except Exception as e:
                return {
                    'project': project,
                    'status': 'error',
                    'error': str(e),
                    'execution_time': 0,
                    'timestamp': datetime.now().isoformat()
                }

        # Callback postępu
        def progress_callback(completed: int, total: int, result: Dict[str, Any]):
            if self.progress_reporter:
                self.progress_reporter.update_progress(completed, total, result)

        try:
            # Rozpocznij progress
            if self.progress_reporter:
                self.progress_reporter.start_progress(len(projects))

            # Uruchom równolegle
            results = self.parallel_runner.run_parallel(
                projects=projects,
                test_function=test_single_project,
                progress_callback=progress_callback
            )

            return results

        finally:
            # Zakończ progress
            if self.progress_reporter:
                self.progress_reporter.finish_progress()