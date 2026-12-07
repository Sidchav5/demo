import shutil
import tempfile
from pathlib import Path

import pytest

from agent.config import load_policy

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def tmp_path():
    """Portable temp dir (avoids shared pytest-of-<user> root, which some sandboxes lock)."""
    with tempfile.TemporaryDirectory(prefix="agent-test-") as d:
        yield Path(d)


@pytest.fixture
def policy():
    return load_policy()


@pytest.fixture
def fixture_file(tmp_path):
    """Copy a non-executable .txt fixture into tmp as a .py file and return its path."""
    def _make(name: str, target: str = "sample.py") -> str:
        dst = tmp_path / target
        shutil.copy(FIX / f"{name}.txt", dst)
        return str(dst)
    return _make
