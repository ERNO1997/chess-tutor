from pathlib import Path

import pytest


@pytest.fixture
def tmp_settings(tmp_path: Path):
    """A temp working directory and an empty environment."""
    return tmp_path, {}
