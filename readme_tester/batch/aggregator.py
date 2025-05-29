"""
Agregator wyników batch processing - analiza i podsumowania
"""

import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional
from collections import defaultdict, Counter

from ..utils.logger import get_logger
from ..exceptions import BatchProcessingError

logger = get_logger(__name__)

class ResultsAggregator:
    """Agregator do analizy wyników batch processing"""

    def __init__(self):
        self.results_cache = {}
        logger.info("ResultsAggregator zainicjalizowany")

    def aggregate_results(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Zagreguj wyniki z batch processing

        Args:
            results: Lista wyników z batch processora

        Returns:
            Zagregowane statystyki i analizy
        """
        logger.info(f"Agregacja wyników: {len(results)} projektów")

        aggregated = {
            'summary': self._calculate_summary_stats(results),
            'error_analysis': self._analyze_errors(results),
            'performance_analysis': self._analyze_performance(results),
            'command_analysis': self._analyze_commands(results),
            'project_categories': self._categorize_projects(results),
            'trends': self._analyze_trends(results),
            'recommendations': self._generate_recommendations(results),
            'timestamp': datetime.now().isoformat(),
            'total_projects': len(results)
        }

        return aggregated

    def _calculate_summary_stats(self, results: List[Dict]) -> Dict[str, Any]:
        """Oblicz podstawowe statystyki podsumowujące"""
        stats = {
            'total_projects': len(results),
            'successful_projects': 0,
            'failed_projects': 0,
            'error_projects': 0,
            'total_execution_time': 0,
            'avg_execution_time': 0,
            'total_commands': 0,
            'successful_commands': 0,
            'failed_commands': 0,
            'avg_commands_per_project': 0,
            'success_rate': 0,
            'failed_project_names': []
        }

        execution_times = []
        command_counts = []

        for result in results:
            execution_time = result.get('execution_time', 0)
            execution_times.append(execution_time)
            stats['total_execution_time'] += execution_time

            if result['status'] == 'success':
                stats['successful_projects'] += 1
            elif result['status'] == 'failed':
                stats['failed_projects'] += 1
                stats['failed_project_names'].append(result['project']['name'])
            elif result['status'] == 'error':
                stats['error_projects'] += 1
                stats['failed_project_names'].append(result['project']['name'])

            # Analiza komend
            if 'test_results' in result:
                test_results = result['test_results']
                total_cmds = test_results.get('total_commands', 0)
                successful_cmds = len(test_results.get('successful_commands', []))
                failed_cmds = len(test_results.get('failed_commands', []))

                command_counts.append(total_cmds)
                stats['total_commands'] += total_cmds
                stats['successful_commands'] += successful_cmds
                stats['failed_commands'] += failed_cmds

        # Oblicz średnie
        if stats['total_projects'] > 0:
            stats['avg_execution_time'] = stats['total_execution_time'] / stats['total_projects']
            stats['success_rate'] = (stats['successful_projects'] / stats['total_projects']) * 100

        if stats['total_commands'] > 0:
            stats['command_success_rate'] = (stats['successful_commands'] / stats['total_commands']) * 100

        if command_counts:
            stats['avg_commands_per_project'] = sum(command_counts) / len(command_counts)
            stats['max_commands_per_project'] = max(command_counts)
            stats['min_commands_per_project'] = min(command_counts)

        if execution_times:
            stats['max_execution_time'] = max(execution_times)
            stats['min_execution_time'] = min(execution_times)

        return stats

    def _analyze_errors(self, results: List[Dict]) -> Dict[str, Any]:
        """Przeanalizuj błędy i ich wzorce"""
        error_analysis = {
            'error_categories': defaultdict(int),
            'common_errors': defaultdict(int),
            'error_commands': defaultdict(int),
            'error_patterns': [],
            'problematic_projects': []
        }

        for result in results:
            if result['status'] in ['failed', 'error']:
                project_name = result['project']['name']

                if result['status'] == 'error':
                    # Błąd systemowy
                    error_msg = result.get('error', 'Unknown error')
                    error_category = self._categorize_error_message(error_msg)
                    error_analysis['error_categories'][error_category] += 1
                    error_analysis['common_errors'][error_msg[:100]] += 1

                elif 'test_results' in result:
                    # Błędy komend
                    failed_commands = result['test_results'].get('failed_commands', [])

                    for cmd_error in failed_commands:
                        command = cmd_error.get('command', '')
                        output = cmd_error.get('output', '')

                        # Kategoryzuj komendę
                        cmd_category = self._categorize_command_for_error(command)
                        error_analysis['error_commands'][cmd_category] += 1

                        # Znajdź wzorce błędów
                        error_pattern = self._extract_error_pattern(output)
                        if error_pattern:
                            error_analysis['common_errors'][error_pattern] += 1

                # Dodaj problematyczny projekt
                error_analysis['problematic_projects'].append({
                    'name': project_name,
                    'url': result['project']['url'],
                    'status': result['status'],
                    'error_count': len(result.get('test_results', {}).get('failed_commands', []))
                })

        # Konwertuj na listy posortowane
        error_analysis['top_error_categories'] = sorted(
            error_analysis['error_categories'].items(),
            key=lambda x: x[1], reverse=True
        )[:10]

        error_analysis['top_common_errors'] = sorted(
            error_analysis['common_errors'].items(),
            key=lambda x: x[1], reverse=True
        )[:10]

        error_analysis['top_error_commands'] = sorted(
            error_analysis['error_commands'].items(),
            key=lambda x: x[1], reverse=True
        )[:10]

        return dict(error_analysis)

    def _categorize_error_message(self, error_msg: str) -> str:
        """Kategoryzuj wiadomość błędu"""
        error_msg_lower = error_msg.lower()

        if any(word in error_msg_lower for word in ['docker', 'container', 'image']):
            return 'docker'
        elif any(word in error_msg_lower for word in ['git', 'clone', 'repository']):
            return 'git'
        elif any(word in error_msg_lower for word in ['network', 'connection', 'timeout']):
            return 'network'
        elif any(word in error_msg_lower for word in ['permission', 'access', 'denied']):
            return 'permissions'
        elif any(word in error_msg_lower for word in ['syntax', 'parsing', 'invalid']):
            return 'syntax'
        else:
            return 'unknown'

    def _categorize_command_for_error(self, command: str) -> str:
        """Kategoryzuj komendę dla analizy błędów"""
        command_lower = command.lower()

        if 'pip install' in command_lower:
            return 'pip_install'
        elif 'poetry install' in command_lower:
            return 'poetry_install'
        elif 'pytest' in command_lower or 'test' in command_lower:
            return 'testing'
        elif any(word in command_lower for word in ['python -m', 'python app']):
            return 'python_execution'
        elif any(word in command_lower for word in ['black', 'flake8', 'mypy']):
            return 'linting'
        elif 'docker' in command_lower:
            return 'docker'
        else:
            return 'other'

    def _extract_error_pattern(self, output: str) -> Optional[str]:
        """Wyciągnij wzorzec błędu z output"""
        if not output:
            return None

        # Typowe wzorce błędów
        patterns = [
            r'ModuleNotFoundError: No module named [\'"]([^\'"]+)[\'"]',
            r'FileNotFoundError: \[Errno 2\] No such file or directory: [\'"]([^\'"]+)[\'"]',
            r'PermissionError: \[Errno 13\] Permission denied',
            r'ERROR: Could not find a version that satisfies the requirement (.+)',
            r'ERROR: No matching distribution found for (.+)',
            r'SyntaxError: (.+)',
            r'ImportError: (.+)',
            r'ConnectionError: (.+)',
            r'TimeoutError: (.+)'
        ]

        import re
        for pattern in patterns:
            match = re.search(pattern, output)
            if match:
                if match.groups():
                    return f"{pattern.split(':')[0]}: {match.group(1)}"
                else:
                    return pattern.split(':')[0]

        # Fallback - pierwsza linia błędu
        error_lines = output.strip().split('\n')
        for line in error_lines:
            if any(word in line.lower() for word in ['error', 'exception', 'failed']):
                return line.strip()[:100]

        return None

    def _analyze_performance(self, results: List[Dict]) -> Dict[str, Any]:
        """Przeanalizuj wydajność wykonywania"""
        performance = {
            'execution_time_distribution': {},
            'command_count_distribution': {},
            'slowest_projects': [],
            'fastest_projects': [],
            'performance_trends': {}
        }

        execution_times = []
        command_counts = []

        for result in results:
            exec_time = result.get('execution_time', 0)
            execution_times.append({
                'project': result['project']['name'],
                'time': exec_time
            })

            if 'test_results' in result:
                cmd_count = result['test_results'].get('total_commands', 0)
                command_counts.append({
                    'project': result['project']['name'],
                    'commands': cmd_count
                })

        # Sortuj projekty według czasu wykonania
        execution_times.sort(key=lambda x: x['time'], reverse=True)
        performance['slowest_projects'] = execution_times[:5]
        performance['fastest_projects'] = execution_times[-5:]

        # Dystrybucja czasów wykonania
        time_ranges = [(0, 30), (30, 60), (60, 180), (180, 300), (300, float('inf'))]
        time_distribution = {f"{r[0]}-{r[1] if r[1] != float('inf') else '300+'}s": 0
                           for r in time_ranges}

        for item in execution_times:
            time = item['time']
            for range_start, range_end in time_ranges:
                if range_start <= time < range_end:
                    range_key = f"{range_start}-{range_end if range_end != float('inf') else '300+'}s"
                    time_distribution[range_key] += 1
                    break

        performance['execution_time_distribution'] = time_distribution

        # Dystrybucja liczby komend
        if command_counts:
            cmd_ranges = [(0, 5), (5, 10), (10, 20), (20, 50), (50, float('inf'))]
            cmd_distribution = {f"{r[0]}-{r[1] if r[1] != float('inf') else '50+'} commands": 0
                              for r in cmd_ranges}

            for item in command_counts:
                cmd_count = item['commands']
                for range_start, range_end in cmd_ranges:
                    if range_start <= cmd_count < range_end:
                        range_key = f"{range_start}-{range_end if range_end != float('inf') else '50+'} commands"
                        cmd_distribution[range_key] += 1
                        break

            performance['command_count_distribution'] = cmd_distribution

        return performance

    def _analyze_commands(self, results: List[Dict]) -> Dict[str, Any]:
        """Przeanalizuj komendy używane w projektach"""
        command_analysis = {
            'command_frequency': defaultdict(int),
            'command_success_rates': defaultdict(lambda: {'total': 0, 'successful': 0}),
            'popular_commands': [],
            'problematic_commands': [],
            'command_categories': defaultdict(int)
        }

        for result in results:
            if 'test_results' not in result:
                continue

            test_results = result['test_results']
            all_commands = (test_results.get('successful_commands', []) +
                          test_results.get('failed_commands', []))

            for cmd_info in all_commands:
                command = cmd_info.get('command', '')
                if not command:
                    continue

                # Normalizuj komendę (usuń specyficzne argumenty)
                normalized_cmd = self._normalize_command(command)

                # Zlicz częstotliwość
                command_analysis['command_frequency'][normalized_cmd] += 1

                # Śledzenie sukcesu
                is_successful = cmd_info in test_results.get('successful_commands', [])
                command_analysis['command_success_rates'][normalized_cmd]['total'] += 1
                if is_successful:
                    command_analysis['command_success_rates'][normalized_cmd]['successful'] += 1

                # Kategoryzuj komendę
                category = self._categorize_command_for_analysis(command)
                command_analysis['command_categories'][category] += 1

        # Oblicz wskaźniki sukcesu
        for cmd, stats in command_analysis['command_success_rates'].items():
            if stats['total'] > 0:
                stats['success_rate'] = (stats['successful'] / stats['total']) * 100

        # Top komendy według częstotliwości
        command_analysis['popular_commands'] = sorted(
            command_analysis['command_frequency'].items(),
            key=lambda x: x[1], reverse=True
        )[:15]

        # Problematyczne komendy (niski wskaźnik sukcesu)
        problematic = []
        for cmd, stats in command_analysis['command_success_rates'].items():
            if stats['total'] >= 3 and stats['success_rate'] < 50:  # Min 3 użycia, <50% sukcesu
                problematic.append((cmd, stats['success_rate'], stats['total']))

        command_analysis['problematic_commands'] = sorted(
            problematic, key=lambda x: x[1]  # Sortuj według success rate
        )[:10]

        return dict(command_analysis)

    def _normalize_command(self, command: str) -> str:
        """Znormalizuj komendę usuwając specyficzne argumenty"""
        import re

        # Usuń ścieżki i nazwy plików
        normalized = re.sub(r'/[^\s]+', '/<path>', command)
        normalized = re.sub(r'[^\s]+\.py', '<file>.py', normalized)
        normalized = re.sub(r'[^\s]+\.txt', '<file>.txt', normalized)

        # Usuń specyficzne wersje
        normalized = re.sub(r'==[\d\.]+', '==<version>', normalized)
        normalized = re.sub(r'>=[\d\.]+', '>=<version>', normalized)

        # Usuń długie argumenty
        normalized = re.sub(r'--[^\s]+=\S+', '--<arg>=<value>', normalized)

        return normalized.strip()

    def _categorize_command_for_analysis(self, command: str) -> str:
        """Kategoryzuj komendę do analizy"""
        command_lower = command.lower()

        if any(word in command_lower for word in ['pip install', 'poetry install']):
            return 'installation'
        elif any(word in command_lower for word in ['pytest', 'test', 'unittest']):
            return 'testing'
        elif any(word in command_lower for word in ['black', 'flake8', 'mypy', 'lint']):
            return 'linting'
        elif any(word in command_lower for word in ['python -m', 'python app', 'run']):
            return 'execution'
        elif 'docker' in command_lower:
            return 'docker'
        elif any(word in command_lower for word in ['build', 'setup']):
            return 'build'
        else:
            return 'other'

    def _categorize_projects(self, results: List[Dict]) -> Dict[str, Any]:
        """Kategoryzuj projekty według typu i charakterystyk"""
        categories = {
            'by_status': defaultdict(list),
            'by_size': defaultdict(list),
            'by_complexity': defaultdict(list),
            'by_language': defaultdict(list)
        }

        for result in results:
            project_name = result['project']['name']

            # Według statusu
            categories['by_status'][result['status']].append(project_name)

            # Według rozmiaru (liczba komend)
            if 'test_results' in result:
                cmd_count = result['test_results'].get('total_commands', 0)
                if cmd_count <= 5:
                    size_category = 'small'
                elif cmd_count <= 15:
                    size_category = 'medium'
                else:
                    size_category = 'large'
                categories['by_size'][size_category].append(project_name)

            # Według złożoności (czas wykonania + liczba błędów)
            exec_time = result.get('execution_time', 0)
            failed_count = len(result.get('test_results', {}).get('failed_commands', []))

            complexity_score = exec_time / 60 + failed_count  # Prosta metryka
            if complexity_score <= 2:
                complexity = 'simple'
            elif complexity_score <= 5:
                complexity = 'moderate'
            else:
                complexity = 'complex'
            categories['by_complexity'][complexity].append(project_name)

        # Konwertuj na zwykłe dicty
        return {k: dict(v) for k, v in categories.items()}

    def _analyze_trends(self, results: List[Dict]) -> Dict[str, Any]:
        """Przeanalizuj trendy w wynikach"""
        trends = {
            'success_trend': 'stable',
            'performance_trend': 'stable',
            'error_trend': 'stable',
            'insights': []
        }

        # Podstawowa analiza trendów
        successful_count = sum(1 for r in results if r['status'] == 'success')
        total_count = len(results)
        success_rate = (successful_count / total_count) * 100 if total_count > 0 else 0

        if success_rate >= 80:
            trends['success_trend'] = 'good'
            trends['insights'].append("Wysoki wskaźnik sukcesu projektów")
        elif success_rate >= 60:
            trends['success_trend'] = 'moderate'
            trends['insights'].append("Umiarkowany wskaźnik sukcesu projektów")
        else:
            trends['success_trend'] = 'poor'
            trends['insights'].append("Niski wskaźnik sukcesu - wymaga uwagi")

        # Analiza wydajności
        avg_time = sum(r.get('execution_time', 0) for r in results) / len(results)
        if avg_time <= 60:
            trends['performance_trend'] = 'good'
            trends['insights'].append("Szybkie wykonywanie testów")
        elif avg_time <= 180:
            trends['performance_trend'] = 'moderate'
        else:
            trends['performance_trend'] = 'slow'
            trends['insights'].append("Długie czasy wykonywania - rozważ optymalizację")

        return trends

    def _generate_recommendations(self, results: List[Dict]) -> List[str]:
        """Generuj rekomendacje na podstawie analizy"""
        recommendations = []

        # Analiza podstawowych statystyk
        summary = self._calculate_summary_stats(results)

        if summary['success_rate'] < 70:
            recommendations.append(
                "Rozważ poprawę instrukcji README - wskaźnik sukcesu poniżej 70%"
            )

        if summary['avg_execution_time'] > 180:
            recommendations.append(
                "Długie czasy wykonywania - rozważ optymalizację komend lub zwiększenie timeout"
            )

        # Analiza błędów
        error_analysis = self._analyze_errors(results)

        if error_analysis['top_error_categories']:
            top_error_category = error_analysis['top_error_categories'][0]
            if top_error_category[0] == 'docker':
                recommendations.append(
                    "Częste błędy Docker - sprawdź konfigurację kontenerów"
                )
            elif top_error_category[0] == 'pip_install':
                recommendations.append(
                    "Problemy z instalacją pakietów - sprawdź requirements i wersje"
                )

        # Analiza komend
        command_analysis = self._analyze_commands(results)

        if command_analysis['problematic_commands']:
            recommendations.append(
                f"Problematyczne komendy wykryte: {len(command_analysis['problematic_commands'])} - "
                "sprawdź instrukcje dla tych komend"
            )

        # Rekomendacje ogólne
        if summary['total_projects'] > 10:
            recommendations.append(
                "Duża liczba projektów - rozważ równoległe przetwarzanie dla lepszej wydajności"
            )

        if not recommendations:
            recommendations.append("Wyniki wyglądają dobrze - kontynuuj obecne podejście")

        return recommendations

    def export_aggregated_results(self, aggregated_results: Dict[str, Any],
                                 output_path: Path, format: str = 'json'):
        """Eksportuj zagregowane wyniki do pliku"""
        output_path = Path(output_path)

        try:
            if format.lower() == 'json':
                with open(output_path, 'w', encoding='utf-8') as f:
                    json.dump(aggregated_results, f, indent=2, ensure_ascii=False)

            elif format.lower() == 'csv':
                self._export_to_csv(aggregated_results, output_path)

            elif format.lower() == 'markdown':
                self._export_to_markdown(aggregated_results, output_path)

            else:
                raise ValueError(f"Nieobsługiwany format: {format}")

            logger.info(f"Wyniki wyeksportowane do: {output_path}")

        except Exception as e:
            logger.error(f"Błąd eksportu wyników: {e}")
            raise BatchProcessingError(f"Nie można wyeksportować wyników: {e}")

    def _export_to_csv(self, results: Dict[str, Any], output_path: Path):
        """Eksportuj główne statystyki do CSV"""
        import csv

        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)

            # Summary stats
            writer.writerow(['Metric', 'Value'])
            summary = results['summary']

            for key, value in summary.items():
                if isinstance(value, (int, float, str)):
                    writer.writerow([key, value])

            writer.writerow([])  # Empty row

            # Top errors
            writer.writerow(['Top Error Categories', 'Count'])
            for error_cat, count in results['error_analysis']['top_error_categories']:
                writer.writerow([error_cat, count])

    def _export_to_markdown(self, results: Dict[str, Any], output_path: Path):
        """Eksportuj wyniki do formatu Markdown"""

        md_content = f"""# Batch Processing Results Report

Generated: {results['timestamp']}
Total Projects: {results['total_projects']}

## Summary Statistics

| Metric | Value |
|--------|-------|
| Total Projects | {results['summary']['total_projects']} |
| Successful Projects | {results['summary']['successful_projects']} |
| Failed Projects | {results['summary']['failed_projects']} |
| Success Rate | {results['summary']['success_rate']:.1f}% |
| Average Execution Time | {results['summary']['avg_execution_time']:.2f}s |
| Total Commands | {results['summary']['total_commands']} |

## Top Error Categories

| Category | Count |
|----------|-------|
"""

        for error_cat, count in results['error_analysis']['top_error_categories']:
            md_content += f"| {error_cat} | {count} |\n"

        md_content += "\n## Recommendations\n\n"
        for i, rec in enumerate(results['recommendations'], 1):
            md_content += f"{i}. {rec}\n"

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(md_content)

    def compare_aggregated_results(self, results1: Dict[str, Any],
                                  results2: Dict[str, Any]) -> Dict[str, Any]:
        """Porównaj dwa zestawy zagregowanych wyników"""

        comparison = {
            'summary_comparison': {},
            'improvements': [],
            'regressions': [],
            'new_errors': [],
            'resolved_errors': []
        }

        # Porównaj podstawowe metryki
        summary1 = results1['summary']
        summary2 = results2['summary']

        for metric in ['success_rate', 'avg_execution_time', 'total_commands']:
            if metric in summary1 and metric in summary2:
                diff = summary2[metric] - summary1[metric]
                comparison['summary_comparison'][metric] = {
                    'old_value': summary1[metric],
                    'new_value': summary2[metric],
                    'difference': diff,
                    'percentage_change': (diff / summary1[metric] * 100) if summary1[metric] != 0 else 0
                }

        # Identyfikuj poprawy i regresje
        success_rate_change = comparison['summary_comparison'].get('success_rate', {}).get('difference', 0)
        if success_rate_change > 5:
            comparison['improvements'].append("Znacząca poprawa wskaźnika sukcesu")
        elif success_rate_change < -5:
            comparison['regressions'].append("Spadek wskaźnika sukcesu")

        time_change = comparison['summary_comparison'].get('avg_execution_time', {}).get('difference', 0)
        if time_change < -30:  # 30s improvement
            comparison['improvements'].append("Poprawa wydajności wykonywania")
        elif time_change > 60:  # 60s regression
            comparison['regressions'].append("Pogorszenie wydajności wykonywania")

        return comparison