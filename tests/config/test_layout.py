"""Repository layout checks — folders only, no service behavior."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_service_folders_exist() -> None:
    for name in (
        "frontend",
        "backend",
        "llm",
        "models",
        "mcp",
        "postgres",
        "qdrant",
        "libs/contracts",
        "docs",
        "scripts",
        "tests",
    ):
        assert (ROOT / name).is_dir(), name


def test_moved_modules_exist() -> None:
    assert (ROOT / "llm" / "docwork_llm" / "agents" / "orchestrator.py").is_file()
    assert (ROOT / "models" / "docwork_models" / "llm.py").is_file()
    assert (ROOT / "mcp" / "docwork_mcp" / "parser.py").is_file()
    assert (ROOT / "libs" / "contracts" / "docwork_contracts" / "common.py").is_file()
    assert not (ROOT / "backend" / "app" / "agents").exists()
