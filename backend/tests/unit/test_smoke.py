from fastapi import FastAPI

from app.main import app


def test_t0_smoke_app_is_fastapi_instance_with_title() -> None:
    assert isinstance(app, FastAPI)
    assert app.title == "Detective AI"
