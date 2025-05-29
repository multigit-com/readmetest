"""
Kreator GitHub issues dla projektów z błędami testowania
"""

import json
import requests
from datetime import datetime
from typing import Dict, Any, Optional, List
from pathlib import Path

from ..utils.logger import get_logger
from .templates import IssueTemplates
from .auth import GitHubAuth

logger = get_logger(__name__)

class GitHubIssueCreator:
    """Klasa do tworzenia GitHub issues dla błędów w testowaniu"""

    def __init__(self, token: str, rate_limit_delay: float = 1.0):
        self.auth = GitHubAuth(token)
        self.templates = IssueTemplates()
        self.rate_limit_delay = rate_limit_delay

        # GitHub API base URL
        self.api_base = "https://api.github.com"

        # Headers dla API
        self.headers = {
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "README-Docker-Tester"
        }

        # Cache dla rate limiting
        self.last_request_time = 0

        logger.info("GitHub Issue Creator zainicjalizowany")

    def create_issue_for_project(self, test_result: Dict[str, Any]) -> Optional[str]:
        """
        Utwórz GitHub issue dla projektu z błędami testowania

        Args:
            test_result: Wynik testu z batch processora

        Returns:
            URL utworzonego issue lub None jeśli błąd
        """
        project = test_result['project']

        # Sprawdź czy projekt ma błędy
        if test_result['status'] not in ['failed', 'error']:
            logger.info(f"Projekt {project['name']} nie ma błędów - pomijam tworzenie issue")
            return None

        try:
            # Przygotuj dane issue
            issue_data = self._prepare_issue_data(test_result)

            # Sprawdź czy issue już istnieje
            existing_issue = self._check_existing_issue(project, issue_data['title'])
            if existing_issue:
                logger.info(f"Issue już istnieje dla {project['name']}: {existing_issue}")
                return existing_issue

            # Utwórz nowe issue
            issue_url = self._create_issue(project, issue_data)

            if issue_url:
                logger.info(f"Utworzono issue dla {project['name']}: {issue_url}")

            return issue_url

        except Exception as e:
            logger.error(f"Błąd tworzenia issue dla {project['name']}: {e}")
            return None

    def _prepare_issue_data(self, test_result: Dict[str, Any]) -> Dict[str, Any]:
        """Przygotuj dane dla GitHub issue"""
        project = test_result['project']

        # Określ typ błędu
        if test_result['status'] == 'error':
            issue_type = 'system_error'
            error_summary = test_result.get('error', 'Unknown error')
            failed_commands = []
        else:
            issue_type = 'test_failures'
            error_summary = f"{len(test_result['test_results']['failed_commands'])} failed commands"
            failed_commands = test_result['test_results']['failed_commands']

        # Przygotuj tytuł
        title = self.templates.generate_title(project['name'], issue_type, error_summary)

        # Przygotuj treść
        body = self.templates.generate_body(test_result, issue_type)

        # Przygotuj labele
        labels = self._generate_labels(test_result)

        return {
            'title': title,
            'body': body,
            'labels': labels
        }

    def _generate_labels(self, test_result: Dict[str, Any]) -> List[str]:
        """Generuj labele dla issue"""
        labels = ['automated-testing', 'readme-docker-tester']

        # Dodaj label według statusu
        if test_result['status'] == 'error':
            labels.append('system-error')
        else:
            labels.append('test-failure')

        # Dodaj labele według typu błędów
        if 'test_results' in test_result:
            failed_commands = test_result['test_results']['failed_commands']

            # Analiza typu komend które się nie powiodły
            command_types = set()
            for cmd in failed_commands:
                command = cmd['command'].lower()
                if 'pip install' in command:
                    command_types.add('pip-install')
                elif 'python' in command:
                    command_types.add('python-execution')
                elif 'poetry' in command:
                    command_types.add('poetry')
                elif 'pytest' in command or 'test' in command:
                    command_types.add('testing')
                elif 'docker' in command:
                    command_types.add('docker')

            labels.extend(command_types)

        # Dodaj tagi z projektu jeśli istnieją
        project_tags = test_result['project'].get('tags', [])
        labels.extend([f"project-{tag}" for tag in project_tags[:3]])  # Max 3 tagi

        return labels[:10]  # GitHub ma limit labelek

    def _check_existing_issue(self, project: Dict[str, Any], title: str) -> Optional[str]:
        """Sprawdź czy issue o podobnym tytule już istnieje"""

        try:
            # Wyszukaj otwarte issues
            search_url = f"{self.api_base}/search/issues"
            query = f'repo:{project["owner"]}/{project["repo"]} is:issue is:open "README Docker Tester"'

            params = {
                'q': query,
                'sort': 'created',
                'order': 'desc'
            }

            response = requests.get(search_url, headers=self.headers, params=params)
            response.raise_for_status()

            data = response.json()

            # Sprawdź czy któreś issue ma podobny tytuł
            for issue in data.get('items', []):
                if 'readme docker tester' in issue['title'].lower():
                    return issue['html_url']

            return None

        except Exception as e:
            logger.warning(f"Nie można sprawdzić istniejących issues: {e}")
            return None

    def _create_issue(self, project: Dict[str, Any], issue_data: Dict[str, Any]) -> Optional[str]:
        """Utwórz nowe GitHub issue"""

        try:
            # Rate limiting
            import time
            current_time = time.time()
            if current_time - self.last_request_time < self.rate_limit_delay:
                time.sleep(self.rate_limit_delay)

            # API endpoint
            url = f"{self.api_base}/repos/{project['owner']}/{project['repo']}/issues"

            # Dane issue
            payload = {
                'title': issue_data['title'],
                'body': issue_data['body'],
                'labels': issue_data['labels']
            }

            # Wyślij request
            response = requests.post(url, headers=self.headers, json=payload)
            self.last_request_time = time.time()

            if response.status_code == 201:
                issue_data_response = response.json()
                return issue_data_response['html_url']
            elif response.status_code == 403:
                logger.error(f"Brak uprawnień do tworzenia issue w {project['name']}")
                return None
            elif response.status_code == 404:
                logger.error(f"Repozytorium nie istnieje: {project['name']}")
                return None
            else:
                logger.error(f"Błąd API GitHub: {response.status_code} - {response.text}")
                return None

        except Exception as e:
            logger.error(f"Błąd wysyłania request do GitHub: {e}")
            return None

    def create_bulk_issues(self, test_results: List[Dict[str, Any]],
                          max_issues: int = 10) -> Dict[str, Any]:
        """
        Utwórz issues dla wielu projektów (z ograniczeniem)

        Args:
            test_results: Lista wyników testów
            max_issues: Maksymalna liczba issues do utworzenia

        Returns:
            Dict z podsumowaniem utworzonych issues
        """
        created_issues = []
        skipped_projects = []
        errors = []

        # Filtruj tylko projekty z błędami
        failed_results = [
            result for result in test_results
            if result['status'] in ['failed', 'error']
        ]

        # Ogranicz liczbę
        if len(failed_results) > max_issues:
            logger.warning(f"Ograniczam tworzenie issues: {len(failed_results)} -> {max_issues}")
            failed_results = failed_results[:max_issues]
            skipped_projects = [r['project']['name'] for r in failed_results[max_issues:]]

        # Utwórz issues
        for result in failed_results:
            try:
                issue_url = self.create_issue_for_project(result)
                if issue_url:
                    created_issues.append({
                        'project': result['project']['name'],
                        'url': issue_url
                    })
                else:
                    errors.append(f"Nie udało się utworzyć issue dla {result['project']['name']}")

            except Exception as e:
                errors.append(f"Błąd przy {result['project']['name']}: {e}")

        return {
            'created_count': len(created_issues),
            'created_issues': created_issues,
            'skipped_projects': skipped_projects,
            'errors': errors,
            'total_processed': len(failed_results)
        }

    def update_issue_with_retest(self, issue_url: str, new_test_result: Dict[str, Any]) -> bool:
        """Zaktualizuj istniejące issue z wynikami ponownego testu"""
        try:
            # Wyciągnij numer issue z URL
            issue_number = issue_url.split('/')[-1]
            project = new_test_result['project']

            # Przygotuj komentarz z nowym testem
            comment_body = self.templates.generate_retest_comment(new_test_result)

            # API endpoint dla komentarzy
            url = f"{self.api_base}/repos/{project['owner']}/{project['repo']}/issues/{issue_number}/comments"

            payload = {'body': comment_body}

            response = requests.post(url, headers=self.headers, json=payload)

            if response.status_code == 201:
                logger.info(f"Zaktualizowano issue {issue_url} z wynikami ponownego testu")
                return True
            else:
                logger.error(f"Błąd aktualizacji issue: {response.status_code}")
                return False

        except Exception as e:
            logger.error(f"Błąd aktualizacji issue {issue_url}: {e}")
            return False