import os
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


@pytest.mark.skipif(os.getenv("CHECK_UI") != "1", reason="Needs seeded running local API")
def test_dashboard(monkeypatch):
    from dotenv import dotenv_values

    monkeypatch.setenv("APP_API_KEY", dotenv_values(".env")["APP_API_KEY"])
    view = AppTest.from_file(str(Path("dashboard/app.py").resolve()), default_timeout=30).run()
    assert not view.exception and not view.error
    assert len(view.metric) == 7
    assert view.radio and view.tabs and view.code
    view.radio[0].set_value(view.radio[0].value).run()
    assert not view.exception
