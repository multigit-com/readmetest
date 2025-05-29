#!/usr/bin/env python3
"""
CLI interface dla README Docker Tester z obsługą batch processing
"""

import click
from pathlib import Path
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from .core.tester import ReadmeTester
from .batch.batch_processor import BatchProcessor
from .batch.url_parser import URLParser
from .github.issue_creator import GitHubIssueCreator
from .utils.logger import setup_logging
from .config import Config

console = Console()

@click.group()
@click.version_option(version="0.1.0", prog_name="README Docker Tester")
@click.option('--verbose', '-v', is_flag=True, help='Więcej szczegółów w logach')
@click.option('--config', '-c', type=click.Path(exists=True), help='Plik konfiguracyjny')
@click.pass_context
def cli(ctx, verbose, config):
    """🐳 README Docker Tester - Automatyczny tester projektów Python w Docker"""
    ctx.ensure_object(dict)
    ctx.obj['verbose'] = verbose
    
    # Setup logging
    setup_logging(verbose=verbose)
    
    # Load config
    ctx.obj['config'] = Config.load(config) if config else Config.load_default()

@cli.command()
@click.argument('github_url')
@click.option('--work-dir', '-w', default='./test_projects', 
              help='Katalog roboczy dla projektu')
@click.option('--python-version', '-p', default='3.9',
              help='Wersja Python dla Docker (3.8, 3.9, 3.10, 3.11)')
@click.option('--timeout', '-t', default=300,
              help='Timeout dla każdej komendy (sekundy)')
@click.option('--cleanup/--no-cleanup', default=True,
              help='Czy usunąć kontener po testach')
@click.option('--create-issue', is_flag=True,
              help='Utwórz GitHub issue jeśli testy się nie powiodą')
@click.option('--github-token', envvar='GITHUB_TOKEN',
              help='GitHub token (lub ustaw GITHUB_TOKEN env var)')
@click.pass_context
def test(ctx, github_url, work_dir, python_version, timeout, cleanup, create_issue, github_token):
    """
    Testuje pojedynczy projekt Python z GitHub w środowisku Docker
    
    GITHUB_URL: URL do repozytorium GitHub (https://github.com/user/repo)
    """
    verbose = ctx.obj['verbose']
    config = ctx.obj['config']
    
    console.print(f"[bold blue]🐳 README Docker Tester v0.1.0[/bold blue]")
    console.print(f"Testowanie: {github_url}")
    
    tester = ReadmeTester(
        work_dir=work_dir,
        python_version=python_version,
        timeout=timeout,
        cleanup=cleanup,
        verbose=verbose
    )
    
    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
            transient=True
        ) as progress:
            task = progress.add_task("Pobieranie projektu...", total=None)
            
            # Pobierz projekt
            project_path = tester.clone_project(github_url)
            progress.update(task, description="Analizowanie README...")
            
            # Przeanalizuj README
            commands = tester.parse_readme(project_path)
            progress.update(task, description="Budowanie obrazu Docker...")
            
            # Zbuduj obraz Docker
            tester.build_docker_image(project_path)
            progress.update(task, description="Wykonywanie testów...")
            
            # Wykonaj testy
            results = tester.run_tests(project_path, commands)
            
            progress.update(task, description="Generowanie raportu...")
        
        # Wyświetl wyniki
        tester.display_results(results)
        
        # Utwórz GitHub issue jeśli włączone i są błędy
        if create_issue and results['failed_commands'] and github_token:
            console.print(f"\n[yellow]🐙 Tworzenie GitHub issue...[/yellow]")
            issue_creator = GitHubIssueCreator(github_token)
            
            # Przygotuj dane w formacie batch processor
            test_result = {
                'project': {'name': github_url.split('/')[-1], 'url': github_url},
                'status': 'failed',
                'test_results': results,
                'timestamp': tester.start_time.isoformat() if hasattr(tester, 'start_time') else None
            }
            
            issue_url = issue_creator.create_issue_for_project(test_result)
            if issue_url:
                console.print(f"[green]✅ Issue utworzony: {issue_url}[/green]")
        
        if results['failed_commands']:
            console.print(f"\n[yellow]💾 Szczegóły błędów zapisane w: {tester.bugs_dir}[/yellow]")
            console.print(f"[yellow]📋 Pełny log: {tester.log_file}[/yellow]")
            return 1
        else:
            console.print("\n[green]✅ Wszystkie testy przeszły pomyślnie![/green]")
            return 0
            
    except KeyboardInterrupt:
        console.print("\n[red]❌ Przerwano przez użytkownika[/red]")
        return 1
    except Exception as e:
        console.print(f"\n[red]❌ Błąd: {e}[/red]")
        if verbose:
            console.print_exception()
        return 1
    finally:
        if cleanup:
            console.print("[dim]🧹 Czyszczenie kontenerów...[/dim]")
            tester.cleanup()

@cli.command()
@click.argument('urls_file', type=click.Path(exists=True))
@click.option('--work-dir', '-w', default='./batch_tests',
              help='Katalog roboczy dla batch testów')
@click.option('--python-version', '-p', default='3.9',
              help='Wersja Python dla Docker')
@click.option('--timeout', '-t', default=300,
              help='Timeout dla każdej komendy (sekundy)')
@click.option('--max-workers', '-j', default=3,
              help='Maksymalna liczba równoległych testów')
@click.option('--create-issues', is_flag=True,
              help='Automatycznie twórz GitHub issues dla błędów')
@click.option('--github-token', envvar='GITHUB_TOKEN',
              help='GitHub token (lub ustaw GITHUB_TOKEN env var)')
@click.option('--filter-tags',
              help='Filtruj projekty według tagów (oddzielone przecinkami)')
@click.option('--filter-owners',
              help='Filtruj projekty według właścicieli (oddzielone przecinkami)')
@click.option('--exclude-tags',
              help='Wyklucz projekty z tagami (oddzielone przecinkami)')
@click.pass_context
def batch(ctx, urls_file, work_dir, python_version, timeout, max_workers, 
          create_issues, github_token, filter_tags, filter_owners, exclude_tags):
    """
    Testuje wiele projektów z pliku git.urls.txt
    
    URLS_FILE: Plik z listą URL projektów GitHub
    """
    verbose = ctx.obj['verbose']
    config = ctx.obj['config']
    
    console.print(f"[bold blue]🐳 README Docker Tester - Batch Mode[/bold blue]")
    console.print(f"Plik URL: {urls_file}")
    
    # Walidacja GitHub token jeśli tworzenie issues włączone
    if create_issues and not github_token:
        console.print("[red]❌ GitHub token jest wymagany dla tworzenia issues[/red]")
        console.print("Użyj --github-token lub ustaw zmienną GITHUB_TOKEN")
        return 1
    
    try:
        # Przygotuj procesor wsadowy
        processor = BatchProcessor(
            work_dir=work_dir,
            python_version=python_version,
            timeout=timeout,
            max_workers=max_workers,
            create_github_issues=create_issues,
            github_token=github_token,
            verbose=verbose
        )
        
        # Parsuj i filtruj projekty
        parser = URLParser()
        all_projects = parser.parse_file(Path(urls_file))
        
        # Zastosuj filtry
        filtered_projects = parser.filter_projects(
            all_projects,
            tags=filter_tags.split(',') if filter_tags else None,
            owners=filter_owners.split(',') if filter_owners else None,
            exclude_tags=exclude_tags.split(',') if exclude_tags else None
        )
        
        if not filtered_projects:
            console.print("[yellow]⚠️ Brak projektów do testowania po zastosowaniu filtrów[/yellow]")
            return 0
        
        console.print(f"📋 Testowanie {len(filtered_projects)} projektów...")
        
        # Wykonaj batch processing
        # Tymczasowo nadpisz parser projects
        processor.url_parser.projects = filtered_projects
        batch_results = processor.process_from_file(Path(urls_file))
        
        console.print(f"\n[green]✅ Batch processing zakończony![/green]")
        console.print(f"[yellow]📁 Wyniki w: {batch_results['session_dir']}[/yellow]")
        
        return 0
        
    except KeyboardInterrupt:
        console.print("\n[red]❌ Przerwano przez użytkownika[/red]")
        return 1
    except Exception as e:
        console.print(f"\n[red]❌ Błąd: {e}[/red]")
        if verbose:
            console.print_exception()
        return 1

@cli.command()
@click.argument('output_file', type=click.Path())
@click.option('--sample', is_flag=True, 
              help='Utwórz plik z przykładowymi projektami')
def create_urls(output_file, sample):
    """
    Utwórz przykładowy plik git.urls.txt
    
    OUTPUT_FILE: Ścieżka do pliku wynikowego
    """
    parser = URLParser()
    
    try:
        if sample:
            parser.create_sample_file(Path(output_file))
            console.print(f"[green]✅ Utworzono przykładowy plik: {output_file}[/green]")
        else:
            # Utwórz pusty szablon
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write("""# Lista projektów GitHub do testowania
# Format: nazwa|url|opis|tagi
# lub po prostu: url

# Przykład:
# my-project|https://github.com/user/repo|Amazing Python project|python,cli

""")
            console.print(f"[green]✅ Utworzono szablon pliku: {output_file}[/green]")
        
        console.print(f"[yellow]💡 Edytuj plik i dodaj swoje projekty[/yellow]")
        
    except Exception as e:
        console.print(f"[red]❌ Błąd tworzenia pliku: {e}[/red]")
        return 1

@cli.command()
@click.argument('urls_file', type=click.Path(exists=True))
def validate_urls(urls_file):
    """
    Waliduj plik git.urls.txt
    
    URLS_FILE: Plik z listą URL do walidacji
    """
    parser = URLParser()
    
    try:
        console.print(f"[blue]🔍 Walidacja pliku: {urls_file}[/blue]")
        
        validation_result = parser.validate_file(Path(urls_file))
        
        if validation_result['valid']:
            console.print(f"[green]✅ Plik jest poprawny![/green]")
            console.print(f"📋 Znaleziono {validation_result['projects']} projektów")
        else:
            console.print(f"[red]❌ Znaleziono błędy w pliku:[/red]")
            for error in validation_result['errors']:
                console.print(f"  • {error}")
        
        console.print(f"\n📊 Statystyki:")
        console.print(f"  • Wszystkie linie: {validation_result['total_lines']}")
        console.print(f"  • Poprawne projekty: {validation_result['projects']}")
        console.print(f"  • Błędy: {len(validation_result['errors'])}")
        
    except Exception as e:
        console.print(f"[red]❌ Błąd walidacji: {e}[/red]")
        return 1

@cli.command()
@click.option('--session-id', help='ID konkretnej sesji do wyświetlenia')
@click.option('--work-dir', '-w', default='./batch_tests',
              help='Katalog z wynikami batch testów')
@click.option('--format', 'output_format', type=click.Choice(['table', 'json', 'csv']),
              default='table', help='Format wyświetlania wyników')
def results(session_id, work_dir, output_format):
    """
    Wyświetl wyniki poprzednich batch testów
    """
    try:
        results_dir = Path(work_dir) / "results"
        
        if session_id:
            # Wyświetl konkretną sesję
            processor = BatchProcessor(work_dir=work_dir)
            session_results = processor.get_session_results(session_id)
            
            if session_results:
                console.print(f"[blue]📊 Wyniki sesji: {session_id}[/blue]")
                if output_format == 'json':
                    import json
                    console.print(json.dumps(session_results, indent=2, ensure_ascii=False))
                else:
                    # Wyświetl w formie tabeli
                    from rich.table import Table
                    table = Table(show_header=True, header_style="bold magenta")
                    table.add_column("Projekt")
                    table.add_column("Status")
                    table.add_column("Sukces/Błędy")
                    table.add_column("Czas (s)")
                    
                    for result in session_results['results']:
                        project_name = result['project']['name']
                        status = result['status']
                        
                        if status == 'error':
                            success_fail = "ERROR"
                        else:
                            tr = result.get('test_results', {})
                            success = len(tr.get('successful_commands', []))
                            failed = len(tr.get('failed_commands', []))
                            success_fail = f"{success}/{failed}"
                        
                        exec_time = f"{result.get('execution_time', 0):.2f}"
                        
                        table.add_row(project_name, status, success_fail, exec_time)
                    
                    console.print(table)
            else:
                console.print(f"[red]❌ Nie znaleziono sesji: {session_id}[/red]")
                return 1
        else:
            # Lista wszystkich sesji
            if not results_dir.exists():
                console.print(f"[yellow]⚠️ Brak katalogu wyników: {results_dir}[/yellow]")
                return 0
            
            sessions = list(results_dir.glob("batch_*"))
            if not sessions:
                console.print("[yellow]⚠️ Brak poprzednich sesji[/yellow]")
                return 0
            
            console.print(f"[blue]📋 Znalezione sesje ({len(sessions)}):[/blue]")
            for session_dir in sorted(sessions, reverse=True):
                session_id = session_dir.name.replace("batch_", "")
                console.print(f"  • {session_id}")
            
            console.print(f"\n[yellow]💡 Użyj --session-id aby zobaczyć szczegóły[/yellow]")
    
    except Exception as e:
        console.print(f"[red]❌ Błąd: {e}[/red]")
        return 1

@cli.command()
@click.option('--work-dir', '-w', default='./batch_tests',
              help='Katalog z wynikami do wyczyszczenia')
@click.option('--keep-days', default=7,
              help='Ile dni wyników zachować')
@click.option('--dry-run', is_flag=True,
              help='Tylko pokaż co zostanie usunięte')
def cleanup(work_dir, keep_days, dry_run):
    """
    Wyczyść stare wyniki batch testów
    """
    try:
        processor = BatchProcessor(work_dir=work_dir)
        
        if dry_run:
            console.print("[yellow]🔍 Tryb podglądu - nic nie zostanie usunięte[/yellow]")
            # TODO: Implement dry run preview
            console.print("Funkcjonalność podglądu będzie dodana w przyszłej wersji")
        else:
            processor.cleanup_old_sessions(keep_days=keep_days)
            console.print(f"[green]✅ Wyczyszczono sesje starsze niż {keep_days} dni[/green]")
    
    except Exception as e:
        console.print(f"[red]❌ Błąd: {e}[/red]")
        return 1

def main():
    """Główna funkcja CLI"""
    try:
        cli()
    except KeyboardInterrupt:
        console.print("\n[red]❌ Przerwano przez użytkownika[/red]")
        return 1
    except Exception as e:
        console.print(f"\n[red]❌ Nieoczekiwany błąd: {e}[/red]")
        return 1

if __name__ == '__main__':
    main()