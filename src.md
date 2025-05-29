readme-docker-tester/
├── pyproject.toml
├── README.md
├── LICENSE
├── .gitignore
├── install.sh
├── config.yaml
├── Dockerfile.template
├── git.urls.txt
├── example_usage.py
├── readme_tester/
│   ├── __init__.py
│   ├── cli.py
│   ├── config.py
│   ├── exceptions.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── tester.py
│   │   ├── docker_manager.py
│   │   ├── git_manager.py
│   │   └── readme_parser.py
│   ├── makefile/
│   │   ├── __init__.py
│   │   ├── generator.py
│   │   ├── validator.py
│   │   └── templates.py
│   ├── batch/
│   │   ├── __init__.py
│   │   ├── batch_processor.py
│   │   ├── url_parser.py
│   │   ├── parallel_runner.py
│   │   └── aggregator.py
│   ├── github/
│   │   ├── __init__.py
│   │   ├── api_client.py
│   │   ├── issue_creator.py
│   │   ├── templates.py
│   │   └── auth.py
│   ├── analyzers/
│   │   ├── __init__.py
│   │   ├── base_analyzer.py
│   │   ├── pip_analyzer.py
│   │   ├── python_analyzer.py
│   │   ├── system_analyzer.py
│   │   └── suggestion_engine.py
│   ├── reporters/
│   │   ├── __init__.py
│   │   ├── base_reporter.py
│   │   ├── json_reporter.py
│   │   ├── html_reporter.py
│   │   ├── console_reporter.py
│   │   └── bug_reporter.py
│   └── utils/
│       ├── __init__.py
│       ├── logger.py
│       ├── helpers.py
│       ├── validators.py
│       └── file_utils.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_tester.py
│   ├── test_parsers.py
│   ├── test_analyzers.py
│   ├── test_github.py
│   ├── test_batch.py
│   ├── test_makefile_generator.py
│   └── test_makefile_validator.py
├── templates/
│   ├── issue_template.md
│   ├── bug_report.json
│   ├── html_report.html
│   ├── makefile_template.j2
│   └── docker_compose.yml
├── configs/
│   ├── default.yaml
│   ├── profiles.yaml
│   ├── analyzers.yaml
│   └── makefile_config.yaml
├── scripts/
│   ├── setup_dev.sh
│   ├── run_examples.sh
│   ├── cleanup_docker.sh
│   ├── generate_docs.py
│   └── batch_makefile_gen.sh
├── docs/
│   ├── installation.md
│   ├── configuration.md
│   ├── github_integration.md
│   ├── batch_processing.md
│   ├── makefile_generator.md
│   ├── makefile_validator.md
│   └── api_reference.md
└── examples/
   ├── git.urls.txt
   ├── single_project.py
   ├── batch_testing.py
   ├── github_issues.py
   ├── custom_config.py
   ├── makefile_usage_examples.py
   └── generated_makefile_example