from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_documentation_files_and_commands_are_present():
    required = (
        "README.md",
        "docs/ARCHITECTURE.md",
        "docs/DEVELOPMENT.md",
        "docs/DATA_MODEL.md",
        "ADMIN_SETUP.txt",
    )
    for relative_path in required:
        assert (ROOT / relative_path).is_file(), relative_path

    readme = (ROOT / "README.md").read_text()
    for command in (
        ".venv/bin/python -m pip install -r requirements.txt",
        ".venv/bin/python -m pytest",
        ".venv/bin/python -m pytest --cov=vatem --cov-report=term-missing",
        ".venv/bin/ruff check .",
        ".venv/bin/python -m flask --app app routes",
    ):
        assert command in readme


def test_documented_paths_exist():
    documented_paths = (
        "app.py",
        "vatem/__init__.py",
        "vatem/domain",
        "vatem/services",
        "vatem/repositories",
        "vatem/web",
        "migrations",
        "tests",
    )
    for relative_path in documented_paths:
        assert (ROOT / relative_path).exists(), relative_path
