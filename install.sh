#!/bin/bash
# Automatyczny instalator README Docker Tester

set -e  # Wyjście przy błędzie

# Kolory dla czytelności
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Funkcje pomocnicze
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Sprawdź wymagania systemowe
check_requirements() {
    print_status "Sprawdzanie wymagań systemowych..."

    # Sprawdź Python
    if ! command -v python3 &> /dev/null; then
        print_error "Python 3 nie jest zainstalowany"
        exit 1
    fi

    PYTHON_VERSION=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
    print_status "Znaleziono Python ${PYTHON_VERSION}"

    # Sprawdź czy Python >= 3.8
    if python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)'; then
        print_success "Python ${PYTHON_VERSION} jest kompatybilny"
    else
        print_error "Wymagany Python >= 3.8, znaleziono ${PYTHON_VERSION}"
        exit 1
    fi

    # Sprawdź Docker
    if ! command -v docker &> /dev/null; then
        print_error "Docker nie jest zainstalowany"
        print_status "Instrukcje instalacji Docker: https://docs.docker.com/get-docker/"
        exit 1
    fi

    # Sprawdź czy Docker działa
    if ! docker info &> /dev/null; then
        print_error "Docker nie jest uruchomiony"
        print_status "Uruchom Docker i spróbuj ponownie"
        exit 1
    fi

    print_success "Docker jest dostępny"

    # Sprawdź Poetry
    if ! command -v poetry &> /dev/null; then
        print_warning "Poetry nie jest zainstalowany"
        print_status "Instaluję Poetry..."
        curl -sSL https://install.python-poetry.org | python3 -

        # Dodaj Poetry do PATH
        export PATH="$HOME/.local/bin:$PATH"

        if ! command -v poetry &> /dev/null; then
            print_error "Nie udało się zainstalować Poetry"
            print_status "Zainstaluj Poetry ręcznie: https://python-poetry.org/docs/#installation"
            exit 1
        fi
    fi

    print_success "Poetry jest dostępny"
}

# Installuj pakiet
install_package() {
    print_status "Instaluję README Docker Tester..."

    # Sprawdź czy jesteśmy w katalogu projektu
    if [ ! -f "pyproject.toml" ]; then
        print_error "Nie znaleziono pliku pyproject.toml"
        print_status "Uruchom skrypt z katalogu głównego projektu"
        exit 1
    fi

    # Zainstaluj zależności
    print_status "Instaluję zależności..."
    poetry install

    # Zbuduj pakiet
    print_status "Buduję pakiet..."
    poetry build

    # Zainstaluj globalnie (opcjonalne)
    read -p "Czy zainstalować globalnie? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        print_status "Instaluję globalnie..."
        pip install --user dist/*.whl
        print_success "Pakiet zainstalowany globalnie"
        print_status "Komenda 'readme-test' jest teraz dostępna"
    else
        print_status "Aby użyć narzędzia, uruchom:"
        print_status "poetry shell"
        print_status "readme-test <github_url>"
    fi
}

# Testy instalacji
test_installation() {
    print_status "Testuję instalację..."

    # Test w środowisku Poetry
    if poetry run readme-test --help &> /dev/null; then
        print_success "Komenda readme-test działa w środowisku Poetry"
    else
        print_error "Problemy z komendą readme-test w Poetry"
        exit 1
    fi

    # Test globalnej instalacji (jeśli zainstalowano)
    if command -v readme-test &> /dev/null; then
        if readme-test --help &> /dev/null; then
            print_success "Komenda readme-test działa globalnie"
        else
            print_warning "Problemy z globalną komendą readme-test"
        fi
    fi
}

# Utwórz przykładowy katalog
setup_example() {
    print_status "Tworzę przykładowy katalog..."

    mkdir -p example_tests
    cd example_tests

    # Utwórz przykładowy skrypt
    cat > test_example.py << 'EOF'
#!/usr/bin/env python3
"""
Przykład użycia README Docker Tester
"""

import os
import sys

# Dodaj parent directory do path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from readme_tester.tester import ReadmeTester

def main():
    # Przetestuj mały przykładowy projekt
    tester = ReadmeTester(verbose=True)

    try:
        # Przykładowy projekt z prostym README
        github_url = "https://github.com/psf/requests"

        print(f"🧪 Testowanie: {github_url}")

        project_path = tester.clone_project(github_url)
        commands = tester.parse_readme(project_path)
        tester.build_docker_image(project_path)
        results = tester.run_tests(project_path, commands)
        tester.display_results(results)

    except Exception as e:
        print(f"❌ Błąd: {e}")
    finally:
        tester.cleanup()

if __name__ == "__main__":
    main()
EOF

    chmod +x test_example.py
    cd ..

    print_success "Przykład utworzony w katalogu example_tests/"
}

# Główna funkcja
main() {
    echo "🐳 README Docker Tester - Instalator"
    echo "======================================"

    check_requirements
    install_package
    test_installation
    setup_example

    echo
    print_success "✅ Instalacja zakończona pomyślnie!"
    echo
    print_status "Sposób użycia:"
    print_status "1. poetry shell                              # Aktywuj środowisko"
    print_status "2. readme-test <github_url>                  # Testuj projekt"
    print_status "3. cd example_tests && python test_example.py # Uruchom przykład"
    echo
    print_status "Dokumentacja: https://github.com/yourusername/readme-docker-tester"
    print_status "Issues: https://github.com/yourusername/readme-docker-tester/issues"
}

# Uruchom instalator
main "$@"