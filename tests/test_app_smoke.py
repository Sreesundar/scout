"""Run the real Streamlit script headlessly."""
from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_app_starts_without_errors():
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"))
    app.run(timeout=60)
    assert not app.exception
