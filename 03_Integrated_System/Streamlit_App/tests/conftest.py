"""Shared fixtures for the FraudLens AI app tests (pytest).

* The saved artifacts are loaded once per session.
* Every test gets its own temporary review log (FRAUDLENS_REVIEW_LOG), so tests never touch a real log.
"""
import sys
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
import app_logic as AL  # noqa: E402


@pytest.fixture(scope="session")
def art():
    return AL.load_artifacts()


@pytest.fixture(scope="session")
def queue(art):
    return art["queue"]


@pytest.fixture(autouse=True)
def temp_review_log(tmp_path, monkeypatch):
    path = tmp_path / "review_log.csv"
    monkeypatch.setattr(AL, "REVIEW_LOG", path)
    monkeypatch.setenv("FRAUDLENS_REVIEW_LOG", str(path))
    return path
