from pathlib import Path
from streamlit.testing.v1 import AppTest
from unittest.mock import patch

def test_app_controls():
    with patch('auth.require_login'), patch('storage.history',return_value=[]):
        app=AppTest.from_file(Path(__file__).resolve().parents[1] / 'app.py').run(timeout=30)
        assert not app.exception
        assert any(x.label=='Optional browser fallback' for x in app.checkbox)
        assert any(x.label=='Start / Resume extraction' for x in app.button)
        assert any(x.label=='Extract saved HTML' for x in app.button)
