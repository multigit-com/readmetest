"""
Szablony dla GitHub issues utworzonych przez README Docker Tester
"""

from datetime import datetime
from typing import Dict, Any, List

class IssueTemplates:
    """Generuje szablony dla GitHub issues"""

    def __init__(self):
        self.tool_name = "README Docker Tester"
        self.tool_version = "0.1.0"
        self.repo_url = "https://github.com/yourusername/readme-docker-tester"

    def generate_title(self, project_name: str, issue_type: str, error_summary: str) -> str:
        """Generuj tytuł issue"""

        if issue_type == 'system_error':
            return f"🐳 [README Docker Tester] System error during automated testing"
        elif issue_type == 'test_failures':
            return f"🐳 [README Docker Tester] Command failures in README instructions"
        else:
            return f"🐳 [README Docker Tester] Issues found during automated testing"

    def generate_body(self, test_result: Dict[str, Any], issue_type: str) -> str:
        """Generuj treść issue"""

        project = test_result['project']
        timestamp = datetime.fromisoformat(test_result['timestamp']).strftime("%Y-%m-%d %H:%M:%S")

        # Nagłówek
        body_parts = [
            f"## 🐳 Automated Testing Report",
            f"",
            f"This issue was automatically created by **{self.tool_name} v{self.tool_version}** during automated testing of README instructions.",
            f"",
            f"**🕒 Test Date:** {timestamp}",
            f"**📦 Project:** {project['name']}",
            f"**🔗 Repository:** {project['url']}",
            f"**🐍 Python Version:** {test_result.get('python_version', 'Unknown')}",
            f"**⏱️ Execution Time:** {test_result.get('execution_time', 0):.2f}s",
            f""
        ]

        if project.get('description'):
            body_parts.extend([
                f"**📝 Description:** {project['description']}",
                f""
            ])

        # Szczegóły błędu
        if issue_type == 'system_error':
            body_parts.extend(self._generate_system_error_section(test_result))
        else:
            body_parts.extend(self._generate_test_failures_section(test_result))

        # Sekcja środowiska
        body_parts.extend(self._generate_environment_section(test_result))

        # Sekcja sugestii
        body_parts.extend(self._generate_suggestions_section(test_result))

        # Footer
        body_parts.extend(self._generate_footer())

        return "\n".join(body_parts)

    def _generate_system_error_section(self, test_result: Dict[str, Any]) -> List[str]:
        """Generuj sekcję błędu systemowego"""
        return [
            "## ❌ System Error",
            "",
            "A system error occurred during the automated testing process:",
            "",
            "```",
            test_result.get('error', 'Unknown error'),
            "```",
            "",
            "This error prevented the testing from completing successfully.",
            ""
        ]

    def _generate_test_failures_section(self, test_result: Dict[str, Any]) -> List[str]:
        """Generuj sekcję błędów testowych"""
        test_results = test_result['test_results']
        failed_commands = test_results['failed_commands']
        successful_commands = test_results['successful_commands']

        sections = [
            "## 📊 Test Results Summary",
            "",
            f"- ✅ **Successful commands:** {len(successful_commands)}",
            f"- ❌ **Failed commands:** {len(failed_commands)}",
            f"- 📋 **Total commands:** {test_results['total_commands']}",
            ""
        ]

        if failed_commands:
            sections.extend([
                "## ❌ Failed Commands",
                "",
                "The following commands from your README failed during automated testing:",
                ""
            ])

            for i, cmd in enumerate(failed_commands[:5], 1):  # Ogranicz do 5 najważniejszych
                sections.extend([
                    f"### {i}. Command Failure",
                    "",
                    f"**Command:** `{cmd['command']}`",
                    "",
                    f"**Exit Code:** {cmd.get('exit_code', 'Unknown')}",
                    "",
                    "**Output:**",
                    "```",
                    cmd.get('output', 'No output available')[:500] + ("..." if len(cmd.get('output', '')) > 500 else ""),
                    "```",
                    ""
                ])

            if len(failed_commands) > 5:
                sections.extend([
                    f"... and {len(failed_commands) - 5} more failed commands.",
                    ""
                ])

        return sections

    def _generate_environment_section(self, test_result: Dict[str, Any]) -> List[str]:
        """Generuj sekcję środowiska testowego"""
        return [
            "## 🐳 Test Environment",
            "",
            "The tests were executed in a Docker container with the following configuration:",
            "",
            f"- **Base Image:** `python:{test_result.get('python_version', '3.9')}-slim`",
            "- **OS:** Debian-based Linux",
            "- **Package Manager:** pip, Poetry (if pyproject.toml detected)",
            "- **Additional Tools:** gcc, git, curl, wget",
            "",
            "The Docker environment includes commonly needed build tools and libraries.",
            ""
        ]

    def _generate_suggestions_section(self, test_result: Dict[str, Any]) -> List[str]:
        """Generuj sekcję z sugestiami"""
        suggestions = [
            "## 💡 Suggested Fixes",
            "",
            "Based on the error analysis, here are some suggestions to improve your README:",
            ""
        ]

        if test_result['status'] == 'error':
            suggestions.extend([
                "- Check if the repository structure matches the README instructions",
                "- Verify that all referenced files exist in the repository",
                "- Ensure the README format is properly structured",
                ""
            ])
        else:
            # Analizuj błędy i dodaj specyficzne sugestie
            test_results = test_result['test_results']
            failed_commands = test_results['failed_commands']

            command_types = {}
            for cmd in failed_commands:
                command = cmd['command'].lower()
                if 'pip install' in command:
                    command_types['pip'] = command_types.get('pip', 0) + 1
                elif 'python' in command:
                    command_types['python'] = command_types.get('python', 0) + 1
                elif 'poetry' in command:
                    command_types['poetry'] = command_types.get('poetry', 0) + 1

            if command_types.get('pip', 0) > 0:
                suggestions.extend([
                    "- **Pip Installation Issues:**",
                    "  - Consider adding `--user` flag for user-level installations",
                    "  - Verify package names and versions are correct",
                    "  - Check if packages are available for the Python version used",
                    ""
                ])

            if command_types.get('python', 0) > 0:
                suggestions.extend([
                    "- **Python Execution Issues:**",
                    "  - Ensure all required dependencies are listed in requirements",
                    "  - Check file paths and working directory assumptions",
                    "  - Verify Python syntax and compatibility",
                    ""
                ])

            if command_types.get('poetry', 0) > 0:
                suggestions.extend([
                    "- **Poetry Issues:**",
                    "  - Ensure pyproject.toml is properly configured",
                    "  - Consider adding Poetry installation step to README",
                    ""
                ])

            suggestions.extend([
                "- **General Recommendations:**",
                "  - Test your README instructions in a fresh environment",
                "  - Consider using virtual environments in your instructions",
                "  - Add error handling examples for common issues",
                ""
            ])

        return suggestions

    def _generate_footer(self) -> List[str]:
        """Generuj stopkę issue"""
        return [
            "---",
            "",
            f"🤖 This issue was created automatically by [{self.tool_name}]({self.repo_url}).",
            "",
            "**What this tool does:** It clones your repository, analyzes the README.md file, extracts shell commands, and runs them in a clean Docker environment to verify they work as documented.",
            "",
            "**How to use this feedback:**",
            "1. Review the failed commands above",
            "2. Test the fixes locally in a clean environment",
            "3. Update your README with corrected instructions",
            "4. Consider adding troubleshooting sections for common issues",
            "",
            "If you believe this is a false positive, please let us know by commenting on this issue.",
            "",
            f"*Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} UTC*"
        ]

    def generate_retest_comment(self, new_test_result: Dict[str, Any]) -> str:
        """Generuj komentarz dla ponownego testu"""
        timestamp = datetime.fromisoformat(new_test_result['timestamp']).strftime("%Y-%m-%d %H:%M:%S")

        if new_test_result['status'] == 'success':
            return f"""## ✅ Retest Successful!

🎉 Great news! The automated testing has been re-run and all commands now pass successfully.

**🕒 Retest Date:** {timestamp}
**⏱️ Execution Time:** {new_test_result.get('execution_time', 0):.2f}s
**✅ Successful Commands:** {len(new_test_result['test_results']['successful_commands'])}
**❌ Failed Commands:** {len(new_test_result['test_results']['failed_commands'])}

The README instructions appear to be working correctly now. This issue can likely be closed.

---
🤖 *Automated retest by {self.tool_name}*"""

        else:
            failed_count = len(new_test_result['test_results']['failed_commands'])
            return f"""## 🔄 Retest Results

**🕒 Retest Date:** {timestamp}
**⏱️ Execution Time:** {new_test_result.get('execution_time', 0):.2f}s
**❌ Still Failing:** {failed_count} commands

Unfortunately, some issues still persist. The most recent failures are:

{self._format_recent_failures(new_test_result['test_results']['failed_commands'][:3])}

---
🤖 *Automated retest by {self.tool_name}*"""

    def _format_recent_failures(self, failed_commands: List[Dict]) -> str:
        """Formatuj najnowsze błędy dla komentarza"""
        if not failed_commands:
            return "No specific failure details available."

        formatted = []
        for i, cmd in enumerate(failed_commands, 1):
            formatted.append(f"**{i}.** `{cmd['command']}`")
            if cmd.get('output'):
                output = cmd['output'][:200] + ("..." if len(cmd['output']) > 200 else "")
                formatted.append(f"   ```\n   {output}\n   ```")

        return "\n".join(formatted)