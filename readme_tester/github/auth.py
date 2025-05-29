"""
GitHub authentication and token management
"""

import os
import json
import keyring
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime, timedelta

import requests

from ..utils.logger import get_logger
from ..exceptions import GitHubAuthError, GitHubAPIError

logger = get_logger(__name__)

class GitHubAuth:
    """Zarządzanie autoryzacją GitHub"""

    def __init__(self, token: Optional[str] = None):
        self.token = token
        self.token_info = None
        self.rate_limit_info = None

        # Próbuj załadować token z różnych źródeł
        if not self.token:
            self.token = self._load_token_from_sources()

        if self.token:
            self._validate_token()

        logger.info(f"GitHubAuth zainicjalizowany: {'token set' if self.token else 'no token'}")

    def _load_token_from_sources(self) -> Optional[str]:
        """Załaduj token z różnych źródeł"""

        sources = [
            self._load_from_env,
            self._load_from_file,
            self._load_from_keyring,
            self._load_from_git_config
        ]

        for source_func in sources:
            try:
                token = source_func()
                if token:
                    logger.info(f"Token załadowany z: {source_func.__name__}")
                    return token
            except Exception as e:
                logger.debug(f"Błąd ładowania z {source_func.__name__}: {e}")

        return None

    def _load_from_env(self) -> Optional[str]:
        """Załaduj token ze zmiennych środowiskowych"""

        env_vars = ['GITHUB_TOKEN', 'GH_TOKEN', 'GITHUB_API_TOKEN']

        for var in env_vars:
            token = os.getenv(var)
            if token and token.strip():
                return token.strip()

        return None

    def _load_from_file(self) -> Optional[str]:
        """Załaduj token z pliku konfiguracyjnego"""

        config_paths = [
            Path.home() / '.github_token',
            Path.home() / '.config' / 'github' / 'token',
            Path('.github_token'),
            Path('github_token.txt')
        ]

        for path in config_paths:
            try:
                if path.exists() and path.is_file():
                    with open(path, 'r') as f:
                        token = f.read().strip()
                        if token:
                            return token
            except Exception as e:
                logger.debug(f"Błąd odczytu z {path}: {e}")

        return None

    def _load_from_keyring(self) -> Optional[str]:
        """Załaduj token z systemowego keyring"""

        try:
            token = keyring.get_password("github", "readme-docker-tester")
            return token
        except Exception as e:
            logger.debug(f"Błąd keyring: {e}")
            return None

    def _load_from_git_config(self) -> Optional[str]:
        """Załaduj token z git config"""

        try:
            import subprocess
            result = subprocess.run(
                ['git', 'config', '--global', 'github.token'],
                capture_output=True,
                text=True,
                timeout=5
            )

            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.strip()

        except Exception as e:
            logger.debug(f"Błąd git config: {e}")

        return None

    def _validate_token(self) -> bool:
        """Waliduj token GitHub"""

        if not self.token:
            return False

        try:
            headers = {
                'Authorization': f'token {self.token}',
                'Accept': 'application/vnd.github.v3+json'
            }

            response = requests.get('https://api.github.com/user', headers=headers, timeout=10)

            if response.status_code == 200:
                self.token_info = response.json()
                logger.info(f"Token walidowany dla użytkownika: {self.token_info.get('login')}")
                return True

            elif response.status_code == 401:
                raise GitHubAuthError("Nieprawidłowy token GitHub")
            elif response.status_code == 403:
                raise GitHubAuthError("Token GitHub wygasł lub ma niewystarczające uprawnienia")
            else:
                raise GitHubAPIError(response.status_code, response.text)

        except requests.RequestException as e:
            raise GitHubAuthError(f"Błąd połączenia z GitHub API: {e}")

    def get_token(self) -> str:
        """Zwróć token lub rzuć wyjątek jeśli nie ma"""

        if not self.token:
            raise GitHubAuthError("Brak tokenu GitHub - ustaw GITHUB_TOKEN lub skonfiguruj token")

        return self.token

    def get_auth_headers(self) -> Dict[str, str]:
        """Zwróć nagłówki autoryzacji"""

        return {
            'Authorization': f'token {self.get_token()}',
            'Accept': 'application/vnd.github.v3+json',
            'User-Agent': 'README-Docker-Tester'
        }

    def check_rate_limit(self) -> Dict[str, Any]:
        """Sprawdź limit API"""

        try:
            headers = self.get_auth_headers()
            response = requests.get('https://api.github.com/rate_limit', headers=headers, timeout=10)

            if response.status_code == 200:
                self.rate_limit_info = response.json()
                return self.rate_limit_info
            else:
                raise GitHubAPIError(response.status_code, response.text)

        except Exception as e:
            logger.warning(f"Nie można sprawdzić rate limit: {e}")
            return {}

    def get_rate_limit_status(self) -> Dict[str, Any]:
        """Zwróć status rate limit"""

        if not self.rate_limit_info:
            self.check_rate_limit()

        if not self.rate_limit_info:
            return {'status': 'unknown'}

        core_limit = self.rate_limit_info.get('rate', {})
        remaining = core_limit.get('remaining', 0)
        limit = core_limit.get('limit', 5000)
        reset_timestamp = core_limit.get('reset', 0)

        # Oblicz czas do reset
        reset_time = datetime.fromtimestamp(reset_timestamp)
        time_to_reset = reset_time - datetime.now()

        return {
            'remaining': remaining,
            'limit': limit,
            'percentage_used': ((limit - remaining) / limit * 100) if limit > 0 else 0,
            'reset_time': reset_time.isoformat(),
            'time_to_reset_minutes': max(0, time_to_reset.total_seconds() / 60),
            'status': 'good' if remaining > 100 else 'warning' if remaining > 10 else 'critical'
        }

    def wait_for_rate_limit_reset(self, min_remaining: int = 10):
        """Czekaj na reset rate limit jeśli potrzeba"""

        rate_status = self.get_rate_limit_status()

        if rate_status['remaining'] < min_remaining:
            wait_time = rate_status['time_to_reset_minutes'] + 1  # +1 minuta buffer

            if wait_time > 0:
                logger.warning(f"Rate limit przekroczony. Czekam {wait_time:.1f} minut...")

                import time
                time.sleep(wait_time * 60)

                # Odśwież informacje o rate limit
                self.check_rate_limit()

    def get_token_info(self) -> Dict[str, Any]:
        """Zwróć informacje o tokenie"""

        if not self.token_info:
            self._validate_token()

        return self.token_info or {}

    def get_token_scopes(self) -> List[str]:
        """Zwróć zakresy (scopes) tokenu"""

        try:
            headers = self.get_auth_headers()
            response = requests.get('https://api.github.com/user', headers=headers, timeout=10)

            if response.status_code == 200:
                scopes_header = response.headers.get('X-OAuth-Scopes', '')
                return [scope.strip() for scope in scopes_header.split(',') if scope.strip()]

        except Exception as e:
            logger.warning(f"Nie można pobrać scopes tokenu: {e}")

        return []

    def validate_scopes_for_issues(self) -> bool:
        """Sprawdź czy token ma uprawnienia do tworzenia issues"""

        required_scopes = ['repo', 'public_repo']
        current_scopes = self.get_token_scopes()

        # Sprawdź czy ma repo (pełne uprawnienia) lub public_repo
        has_repo_access = any(scope in current_scopes for scope in required_scopes)

        if not has_repo_access:
            logger.warning(f"Token może nie mieć uprawnień do issues. "
                          f"Aktualne scopes: {current_scopes}")
            return False

        return True

    def save_token_to_keyring(self, token: str) -> bool:
        """Zapisz token do systemowego keyring"""

        try:
            keyring.set_password("github", "readme-docker-tester", token)
            logger.info("Token zapisany do keyring")
            return True
        except Exception as e:
            logger.warning(f"Nie można zapisać do keyring: {e}")
            return False

    def save_token_to_file(self, token: str, file_path: Optional[Path] = None) -> bool:
        """Zapisz token do pliku"""

        if file_path is None:
            file_path = Path.home() / '.github_token'

        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)

            with open(file_path, 'w') as f:
                f.write(token)

            # Ustaw restrykcyjne uprawnienia (tylko owner może czytać)
            file_path.chmod(0o600)

            logger.info(f"Token zapisany do: {file_path}")
            return True

        except Exception as e:
            logger.error(f"Nie można zapisać tokenu do {file_path}: {e}")
            return False

    def interactive_token_setup(self) -> bool:
        """Interaktywna konfiguracja tokenu"""

        print("\n🔑 Konfiguracja tokenu GitHub")
        print("=" * 40)
        print("Aby używać funkcji GitHub issues, potrzebujesz Personal Access Token.")
        print("1. Idź do: https://github.com/settings/tokens")
        print("2. Kliknij 'Generate new token (classic)'")
        print("3. Wybierz scope 'repo' lub 'public_repo'")
        print("4. Skopiuj wygenerowany token")
        print()

        token = input("Wklej token GitHub: ").strip()

        if not token:
            print("❌ Brak tokenu - anulowano")
            return False

        # Waliduj token
        try:
            temp_auth = GitHubAuth(token)
            temp_auth._validate_token()

            print("✅ Token prawidłowy!")

            # Zapytaj gdzie zapisać
            save_choice = input("Zapisać token? (1=keyring, 2=plik, 3=tylko w pamięci): ").strip()

            if save_choice == "1":
                if self.save_token_to_keyring(token):
                    print("✅ Token zapisany do keyring")
                else:
                    print("⚠️ Nie można zapisać do keyring")

            elif save_choice == "2":
                if self.save_token_to_file(token):
                    print("✅ Token zapisany do pliku")
                else:
                    print("⚠️ Nie można zapisać do pliku")

            # Ustaw token w bieżącej instancji
            self.token = token
            self.token_info = temp_auth.token_info

            return True

        except GitHubAuthError as e:
            print(f"❌ Błąd tokenu: {e}")
            return False
        except Exception as e:
            print(f"❌ Nieoczekiwany błąd: {e}")
            return False

    def clear_stored_tokens(self):
        """Wyczyść zapisane tokeny"""

        # Keyring
        try:
            keyring.delete_password("github", "readme-docker-tester")
            logger.info("Token usunięty z keyring")
        except Exception:
            pass

        # Pliki
        token_files = [
            Path.home() / '.github_token',
            Path.home() / '.config' / 'github' / 'token'
        ]

        for file_path in token_files:
            try:
                if file_path.exists():
                    file_path.unlink()
                    logger.info(f"Token usunięty z: {file_path}")
            except Exception as e:
                logger.warning(f"Nie można usunąć {file_path}: {e}")

    def __str__(self) -> str:
        """String representation"""
        if self.token_info:
            return f"GitHubAuth(user={self.token_info.get('login')}, token={'***' + self.token[-4:] if self.token else None})"
        else:
            return f"GitHubAuth(token={'set' if self.token else 'not set'})"