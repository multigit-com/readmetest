"""
GitHub integration module - API client, issue creation, authentication
"""

from .api_client import GitHubAPIClient
from .issue_creator import GitHubIssueCreator
from .templates import IssueTemplates
from .auth import GitHubAuth

__all__ = [
    "GitHubAPIClient",
    "GitHubIssueCreator",
    "IssueTemplates",
    "GitHubAuth"
]