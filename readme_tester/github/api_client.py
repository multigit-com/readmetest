"""
GitHub API client - low-level operations, rate limiting, error handling
"""

import time
import json
from typing import Dict, Any, Optional, List
from urllib.parse import urljoin
from datetime import datetime

import requests

from ..utils.logger import get_logger
from ..exceptions import GitHubAPIError, RateLimitError, GitHubAuthError
from .auth import GitHubAuth

logger = get_logger(__name__)

class GitHubAPIClient:
    """Low-level GitHub API client"""

    def __init__(self, auth: GitHubAuth, base_url: str = "https://api.github.com"):
        self.auth = auth
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()

        # Rate limiting
        self.rate_limit_remaining = None
        self.rate_limit_reset = None
        self.last_rate_limit_check = None

        # Request tracking
        self.requests_made = 0
        self.last_request_time = None

        # Configure session
        self.session.headers.update(self.auth.get_auth_headers())

        logger.info("GitHub API client zainicjalizowany")

    def get(self, endpoint: str, params: Optional[Dict] = None, **kwargs) -> Dict[str, Any]:
        """Wykonaj GET request"""
        return self._request('GET', endpoint, params=params, **kwargs)

    def post(self, endpoint: str, data: Optional[Dict] = None, **kwargs) -> Dict[str, Any]:
        """Wykonaj POST request"""
        return self._request('POST', endpoint, json=data, **kwargs)

    def put(self, endpoint: str, data: Optional[Dict] = None, **kwargs) -> Dict[str, Any]:
        """Wykonaj PUT request"""
        return self._request('PUT', endpoint, json=data, **kwargs)

    def patch(self, endpoint: str, data: Optional[Dict] = None, **kwargs) -> Dict[str, Any]:
        """Wykonaj PATCH request"""
        return self._request('PATCH', endpoint, json=data, **kwargs)

    def delete(self, endpoint: str, **kwargs) -> Dict[str, Any]:
        """Wykonaj DELETE request"""
        return self._request('DELETE', endpoint, **kwargs)

    def _request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """Wykonaj HTTP request z obsługą rate limiting i błędów"""

        # Sprawdź rate limit przed requestem
        self._check_rate_limit()

        # Przygotuj URL
        url = self._build_url(endpoint)

        # Dodaj timeout jeśli nie podano
        kwargs.setdefault('timeout', 30)

        try:
            logger.debug(f"GitHub API: {method} {endpoint}")

            # Wykonaj request
            response = self.session.request(method, url, **kwargs)

            # Aktualizuj rate limit info
            self._update_rate_limit_info(response)

            # Track request
            self.requests_made += 1
            self.last_request_time = datetime.now()

            # Handle response
            return self._handle_response(response)

        except requests.RequestException as e:
            logger.error(f"Request error: {e}")
            raise GitHubAPIError(0, f"Request failed: {e}")

    def _build_url(self, endpoint: str) -> str:
        """Zbuduj pełny URL"""
        endpoint = endpoint.lstrip('/')
        return f"{self.base_url}/{endpoint}"

    def _check_rate_limit(self):
        """Sprawdź i zarządzaj rate limiting"""

        # Sprawdź czy mamy aktualne info o rate limit
        now = datetime.now()

        if (self.last_rate_limit_check is None or
            (now - self.last_rate_limit_check).total_seconds() > 300):  # 5 minut

            try:
                rate_info = self.auth.check_rate_limit()
                if rate_info:
                    core_rate = rate_info.get('rate', {})
                    self.rate_limit_remaining = core_rate.get('remaining')
                    self.rate_limit_reset = core_rate.get('reset')

                self.last_rate_limit_check = now

            except Exception as e:
                logger.warning(f"Nie można sprawdzić rate limit: {e}")

        # Sprawdź czy nie przekroczyliśmy limitu
        if self.rate_limit_remaining is not None and self.rate_limit_remaining < 10:
            if self.rate_limit_reset:
                reset_time = datetime.fromtimestamp(self.rate_limit_reset)
                wait_time = (reset_time - now).total_seconds() + 60  # +60s buffer

                if wait_time > 0:
                    logger.warning(f"Rate limit low ({self.rate_limit_remaining}). "
                                 f"Waiting {wait_time:.0f}s...")
                    time.sleep(wait_time)

        # Basic rate limiting - nie więcej niż 1 request/sekundę
        if self.last_request_time:
            time_since_last = (now - self.last_request_time).total_seconds()
            if time_since_last < 1.0:
                time.sleep(1.0 - time_since_last)

    def _update_rate_limit_info(self, response: requests.Response):
        """Aktualizuj informacje o rate limit z response headers"""

        headers = response.headers

        if 'X-RateLimit-Remaining' in headers:
            try:
                self.rate_limit_remaining = int(headers['X-RateLimit-Remaining'])
            except ValueError:
                pass

        if 'X-RateLimit-Reset' in headers:
            try:
                self.rate_limit_reset = int(headers['X-RateLimit-Reset'])
            except ValueError:
                pass

    def _handle_response(self, response: requests.Response) -> Dict[str, Any]:
        """Obsłuż response i błędy"""

        # Log response
        logger.debug(f"GitHub API response: {response.status_code}")

        # Handle different status codes
        if response.status_code == 200:
            return self._parse_json_response(response)

        elif response.status_code == 201:
            return self._parse_json_response(response)

        elif response.status_code == 204:
            return {}  # No content

        elif response.status_code == 304:
            return {}  # Not modified

        elif response.status_code == 401:
            raise GitHubAuthError("Unauthorized - check GitHub token")

        elif response.status_code == 403:
            # Może być rate limit lub brak uprawnień
            if 'rate limit' in response.text.lower():
                raise RateLimitError("GitHub API rate limit exceeded")
            else:
                raise GitHubAuthError(f"Forbidden - insufficient permissions: {response.text}")

        elif response.status_code == 404:
            raise GitHubAPIError(404, "Resource not found")

        elif response.status_code == 422:
            # Validation error
            error_data = self._parse_json_response(response)
            error_message = error_data.get('message', 'Validation failed')
            raise GitHubAPIError(422, f"Validation error: {error_message}")

        elif 400 <= response.status_code < 500:
            # Client error
            try:
                error_data = self._parse_json_response(response)
                error_message = error_data.get('message', response.text)
            except:
                error_message = response.text

            raise GitHubAPIError(response.status_code, f"Client error: {error_message}")

        elif 500 <= response.status_code < 600:
            # Server error
            raise GitHubAPIError(response.status_code, f"GitHub server error: {response.text}")

        else:
            # Unexpected status code
            raise GitHubAPIError(response.status_code, f"Unexpected response: {response.text}")

    def _parse_json_response(self, response: requests.Response) -> Dict[str, Any]:
        """Parsuj JSON response"""

        try:
            return response.json()
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON response: {e}")
            raise GitHubAPIError(response.status_code, f"Invalid JSON response: {e}")

    def paginate(self, endpoint: str, params: Optional[Dict] = None,
                per_page: int = 100, max_pages: Optional[int] = None) -> List[Dict[str, Any]]:
        """Pobierz wszystkie strony z paginowanego endpoint"""

        all_items = []
        page = 1

        if params is None:
            params = {}

        params = params.copy()
        params['per_page'] = per_page

        while True:
            if max_pages and page > max_pages:
                break

            params['page'] = page

            try:
                response_data = self.get(endpoint, params=params)

                # GitHub API zwraca listę lub dict z listą
                if isinstance(response_data, list):
                    items = response_data
                elif isinstance(response_data, dict) and 'items' in response_data:
                    items = response_data['items']
                else:
                    logger.warning(f"Unexpected paginated response format: {type(response_data)}")
                    break

                if not items:
                    break  # Brak więcej elementów

                all_items.extend(items)

                # Sprawdź czy są więcej strony
                if len(items) < per_page:
                    break  # Ostatnia strona

                page += 1

            except GitHubAPIError as e:
                if e.status_code == 404:
                    break  # Brak więcej stron
                else:
                    raise

        logger.info(f"Pobrano {len(all_items)} elementów z {page} stron")
        return all_items

    def search(self, query: str, search_type: str = 'repositories',
              **kwargs) -> Dict[str, Any]:
        """Wykonaj search w GitHub"""

        valid_search_types = ['repositories', 'code', 'commits', 'issues', 'topics', 'users']

        if search_type not in valid_search_types:
            raise ValueError(f"Invalid search type. Must be one of: {valid_search_types}")

        params = {'q': query}
        params.update(kwargs)

        return self.get(f'/search/{search_type}', params=params)

    def get_repository(self, owner: str, repo: str) -> Dict[str, Any]:
        """Pobierz informacje o repozytorium"""
        return self.get(f'/repos/{owner}/{repo}')

    def get_repository_issues(self, owner: str, repo: str,
                             state: str = 'open', **kwargs) -> List[Dict[str, Any]]:
        """Pobierz issues z repozytorium"""

        params = {'state': state}
        params.update(kwargs)

        return self.paginate(f'/repos/{owner}/{repo}/issues', params=params)

    def create_issue(self, owner: str, repo: str, title: str,
                    body: Optional[str] = None,
                    labels: Optional[List[str]] = None,
                    assignees: Optional[List[str]] = None) -> Dict[str, Any]:
        """Utwórz nowe issue"""

        data = {
            'title': title
        }

        if body:
            data['body'] = body

        if labels:
            data['labels'] = labels

        if assignees:
            data['assignees'] = assignees

        return self.post(f'/repos/{owner}/{repo}/issues', data=data)

    def update_issue(self, owner: str, repo: str, issue_number: int,
                    **kwargs) -> Dict[str, Any]:
        """Aktualizuj issue"""

        return self.patch(f'/repos/{owner}/{repo}/issues/{issue_number}', data=kwargs)

    def add_issue_comment(self, owner: str, repo: str, issue_number: int,
                         body: str) -> Dict[str, Any]:
        """Dodaj komentarz do issue"""

        data = {'body': body}
        return self.post(f'/repos/{owner}/{repo}/issues/{issue_number}/comments', data=data)

    def get_user(self, username: Optional[str] = None) -> Dict[str, Any]:
        """Pobierz informacje o użytkowniku"""

        if username:
            return self.get(f'/users/{username}')
        else:
            return self.get('/user')  # Authenticated user

    def get_rate_limit_status(self) -> Dict[str, Any]:
        """Pobierz aktualny status rate limit"""
        return self.get('/rate_limit')

    def test_connection(self) -> bool:
        """Testuj połączenie z GitHub API"""

        try:
            self.get_user()
            return True
        except Exception as e:
            logger.error(f"Test połączenia nieudany: {e}")
            return False

    def get_request_stats(self) -> Dict[str, Any]:
        """Zwróć statystyki requestów"""

        return {
            'requests_made': self.requests_made,
            'last_request_time': self.last_request_time.isoformat() if self.last_request_time else None,
            'rate_limit_remaining': self.rate_limit_remaining,
            'rate_limit_reset': datetime.fromtimestamp(self.rate_limit_reset).isoformat() if self.rate_limit_reset else None
        }