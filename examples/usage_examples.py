#!/usr/bin/env python3
"""
Przykłady użycia README Docker Tester z nowymi funkcjami
"""

import os
from pathlib import Path
from readme_tester.batch.batch_processor import BatchProcessor
from readme_tester.batch.url_parser import URLParser
from readme_tester.github.issue_creator import GitHubIssueCreator


def example_1_single_project():
    """Przykład 1: Test pojedynczego projektu"""
    print("🧪 Przykład 1: Test pojedynczego projektu")
    print("=" * 50)

    from readme_tester.core.tester import ReadmeTester

    tester = ReadmeTester(
        work_dir="./example_tests",
        python_version="3.9",
        verbose=True
    )

    try:
        # Test popularnej biblioteki
        github_url = "https://github.com/psf/requests"

        project_path = tester.clone_project(github_url)
        commands = tester.parse_readme(project_path)
        tester.build_docker_image(project_path)
        results = tester.run_tests(project_path, commands)
        tester.display_results(results)

    except Exception as e:
        print(f"❌ Błąd: {e}")
    finally:
        tester.cleanup()


def example_2_batch_processing():
    """Przykład 2: Batch processing z pliku URLs"""
    print("\n🔄 Przykład 2: Batch processing")
    print("=" * 50)

    # Utwórz przykładowy plik URLs
    urls_file = Path("./example_git_urls.txt")
    parser = URLParser()

    if not urls_file.exists():
        parser.create_sample_file(urls_file)
        print(f"✅ Utworzono przykładowy plik: {urls_file}")

    # Wykonaj batch processing
    processor = BatchProcessor(
        work_dir="./batch_example",
        max_workers=2,  # Tylko 2 równoległe dla przykładu
        verbose=True
    )

    try:
        # Waliduj plik
        validation = parser.validate_file(urls_file)
        print(f"📋 Walidacja: {validation['projects']} projektów, {len(validation['errors'])} błędów")

        # Przetwarzaj tylko pierwsze 3 projekty dla przykładu
        all_projects = parser.parse_file(urls_file)
        test_projects = all_projects[:3]  # Ogranicz dla przykładu

        # Nadpisz tymczasowo parser
        parser.projects = test_projects

        results = processor.process_from_file(urls_file)
        print(f"✅ Batch processing zakończony: {results['session_id']}")

    except Exception as e:
        print(f"❌ Błąd: {e}")


def example_3_filtering_projects():
    """Przykład 3: Filtrowanie projektów według tagów"""
    print("\n🔍 Przykład 3: Filtrowanie projektów")
    print("=" * 50)

    parser = URLParser()
    urls_file = Path("./example_git_urls.txt")

    if urls_file.exists():
        # Wczytaj wszystkie projekty
        all_projects = parser.parse_file(urls_file)
        print(f"📋 Wszystkie projekty: {len(all_projects)}")

        # Filtruj według tagów
        web_projects = parser.filter_projects(all_projects, tags=['web'])
        print(f"🌐 Projekty web: {len(web_projects)}")
        for p in web_projects[:3]:
            print(f"  • {p['name']}: {p.get('description', 'No description')}")

        # Filtruj według właścicieli
        psf_projects = parser.filter_projects(all_projects, owners=['psf'])
        print(f"🏢 Projekty PSF: {len(psf_projects)}")
        for p in psf_projects:
            print(f"  • {p['name']}")

        # Wyklucz ciężkie projekty ML
        light_projects = parser.filter_projects(all_projects, exclude_tags=['ml', 'deep-learning'])
        print(f"⚡ Lekkie projekty (bez ML): {len(light_projects)}")


def example_4_github_issues():
    """Przykład 4: Tworzenie GitHub issues (wymaga tokenu)"""
    print("\n🐙 Przykład 4: GitHub issues")
    print("=" * 50)

    github_token = os.getenv('GITHUB_TOKEN')

    if not github_token:
        print("⚠️ Brak GITHUB_TOKEN - ustaw zmienną środowiskową aby przetestować")
        print("export GITHUB_TOKEN=your_github_token")
        return

    # Symuluj wynik testu z błędami
    test_result = {
        'project': {
            'name': 'example-project',
            'url': 'https://github.com/user/example-project',
            'owner': 'user',
            'repo': 'example-project',
            'description': 'Example project for testing'
        },
        'status': 'failed',
        'test_results': {
            'total_commands': 5,
            'successful_commands': [
                {'command': 'python --version', 'output': 'Python 3.9.0'}
            ],
            'failed_commands': [
                {
                    'command': 'pip install non-existent-package',
                    'exit_code': 1,
                    'output': 'ERROR: Could not find a version that satisfies the requirement non-existent-package'
                },
                {
                    'command': 'python missing_file.py',
                    'exit_code': 2,
                    'output': 'python: can\'t open file \'missing_file.py\': [Errno 2] No such file or directory'
                }
            ]
        },
        'execution_time': 45.5,
        'timestamp': '2024-11-29T14:30:22'
    }

    # Utworz issue creator (tylko przykład - nie tworzy prawdziwego issue)
    issue_creator = GitHubIssueCreator(github_token)

    print("📝 Przykładowy szablon issue:")
    title = issue_creator.templates.generate_title(
        test_result['project']['name'],
        'test_failures',
        '2 failed commands'
    )
    print(f"Title: {title}")

    body = issue_creator.templates.generate_body(test_result, 'test_failures')
    print(f"\nBody preview (first 300 chars):\n{body[:300]}...")

    print("\n⚠️ To demo - prawdziwe issue nie zostało utworzone")


def example_5_advanced_batch():
    """Przykład 5: Zaawansowany batch processing z GitHub issues"""
    print("\n🚀 Przykład 5: Zaawansowany batch processing")
    print("=" * 50)

    github_token = os.getenv('GITHUB_TOKEN')

    processor = BatchProcessor(
        work_dir="./advanced_batch",
        python_version="3.10",
        max_workers=2,
        create_github_issues=bool(github_token),  # Tylko jeśli jest token
        github_token=github_token,
        verbose=True
    )

    # Utwórz mały plik testowy
    test_urls_file = Path("./test_small.txt")
    with open(test_urls_file, 'w') as f:
        f.write("""# Mały test
requests|https://github.com/psf/requests|HTTP library|http,popular
click|https://github.com/pallets/click|CLI toolkit|cli,tools
""")

    try:
        results = processor.process_from_file(test_urls_file)

        print(f"\n📊 Wyniki sesji: {results['session_id']}")
        print(f"✅ Pomyślne: {results['summary']['successful_projects']}")
        print(f"❌ Błędy: {results['summary']['failed_projects']}")

        if github_token and results['summary']['failed_projects'] > 0:
            print("🐙 GitHub issues zostały utworzone dla projektów z błędami")

    except Exception as e:
        print(f"❌ Błąd: {e}")
    finally:
        # Wyczyść testowy plik
        if test_urls_file.exists():
            test_urls_file.unlink()


def example_6_cli_examples():
    """Przykład 6: Przykłady użycia CLI"""
    print("\n💻 Przykład 6: Przykłady CLI")
    print("=" * 50)

    print("Podstawowe użycie CLI:")
    print()

    cli_examples = [
        "# Test pojedynczego projektu",
        "readme-test https://github.com/psf/requests",
        "",
        "# Test z niestandardowymi ustawieniami",
        "readme-test https://github.com/pallets/flask -p 3.11 -t 600 -v",
        "",
        "# Batch testing z pliku",
        "readme-test batch git.urls.txt",
        "",
        "# Batch testing z filtrami",
        "readme-test batch git.urls.txt --filter-tags web,api --max-workers 4",
        "",
        "# Batch testing z tworzeniem GitHub issues",
        "export GITHUB_TOKEN=your_token",
        "readme-test batch git.urls.txt --create-issues",
        "",
        "# Utworzenie przykładowego pliku URLs",
        "readme-test create-urls my_projects.txt --sample",
        "",
        "# Walidacja pliku URLs",
        "readme-test validate-urls git.urls.txt",
        "",
        "# Wyświetlenie wyników poprzednich testów",
        "readme-test results",
        "readme-test results --session-id 20241129_143022",
        "",
        "# Czyszczenie starych wyników",
        "readme-test cleanup --keep-days 3"
    ]

    for line in cli_examples:
        if line.startswith('#'):
            print(f"\033[92m{line}\033[0m")  # Zielony komentarz
        elif line.startswith('readme-test'):
            print(f"\033[94m{line}\033[0m")  # Niebieska komenda
        else:
            print(line)


def example_7_programmatic_api():
    """Przykład 7: Programmatyczne API"""
    print("\n🐍 Przykład 7: Programmatyczne API")
    print("=" * 50)

    # Przykład zaawansowanego użycia API
    print("Przykład zaawansowanego pipeline'u:")

    code_example = '''
from readme_tester.batch.batch_processor import BatchProcessor
from readme_tester.batch.url_parser import URLParser
from datetime import datetime

# 1. Utwórz i skonfiguruj procesor
processor = BatchProcessor(
    work_dir=f"./tests_{datetime.now().strftime('%Y%m%d')}",
    python_version="3.9",
    max_workers=4,
    create_github_issues=True,
    github_token=os.getenv('GITHUB_TOKEN')
)

# 2. Przygotuj listę projektów
parser = URLParser()
projects = parser.parse_file(Path("projects.txt"))

# 3. Filtruj projekty według kryteriów
web_projects = parser.filter_projects(projects, tags=['web'])
small_projects = [p for p in web_projects if 'micro' in p.get('description', '')]

# 4. Wykonaj testy
results = processor.process_from_file(Path("filtered_projects.txt"))

# 5. Analizuj wyniki
for result in results['results']:
    if result['status'] == 'failed':
        failed_commands = result['test_results']['failed_commands']
        print(f"❌ {result['project']['name']}: {len(failed_commands)} błędów")

        # Analizuj typy błędów
        error_types = analyze_error_patterns(failed_commands)
        if 'pip_install' in error_types:
            print("  • Problemy z instalacją pakietów")
        if 'missing_files' in error_types:
            print("  • Brakujące pliki w README")

# 6. Generuj raport
generate_executive_summary(results)
'''

    print(code_example)


def main():
    """Uruchom wszystkie przykłady"""
    print("🐳 README Docker Tester - Przykłady użycia")
    print("=" * 60)

    examples = [
        example_1_single_project,
        example_2_batch_processing,
        example_3_filtering_projects,
        example_4_github_issues,
        example_5_advanced_batch,
        example_6_cli_examples,
        example_7_programmatic_api
    ]

    for i, example_func in enumerate(examples, 1):
        try:
            example_func()
            if i < len(examples):
                input(f"\n🔄 Naciśnij Enter aby przejść do przykładu {i + 1}...")
        except KeyboardInterrupt:
            print("\n❌ Przerwano przez użytkownika")
            break
        except Exception as e:
            print(f"\n❌ Błąd w przykładzie {i}: {e}")
            continue

    print("\n✅ Wszystkie przykłady zakończone!")
    print("\n💡 Kolejne kroki:")
    print("1. Zainstaluj paczkę: poetry install")
    print("2. Utwórz plik git.urls.txt z projektami do testowania")
    print("3. Uruchom: readme-test batch git.urls.txt")
    print("4. Sprawdź wyniki w katalogu ./batch_tests/results/")


if __name__ == "__main__":
    main()