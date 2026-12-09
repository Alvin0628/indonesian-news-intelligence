from pathlib import Path

import pytest
from pydantic import ValidationError

from newsintel.config import Settings, load_settings


def test_load_and_override():
    root = Path(__file__).resolve().parents[2]
    settings = load_settings(root, Path("experiments/configs/example.yaml"))
    assert settings.seed == 123
    assert settings.paths.data == root / "data"


def test_invalid_seed():
    with pytest.raises(ValidationError):
        Settings(seed=-1)
